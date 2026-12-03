"""Servicios de control de capacidad operativa por sede y franja horaria (HU-E1, HU-E3)."""

from django.utils import timezone

from .models import Pedido, Sede, TopeCapacidadSede


class CapacidadAlcanzadaError(Exception):
    """Se lanza cuando una sede supera su tope de pedidos simultáneos (HU-E3)."""

    def __init__(self, payload: dict):
        self.payload = payload
        super().__init__(payload.get("detail", "Capacidad operativa alcanzada."))


ESTADOS_CARGA_COCINA = (
    Pedido.Estado.PENDIENTE,
    Pedido.Estado.PREPARANDO,
)


def obtener_franja_activa(sede: Sede, hora=None):
    """Retorna la franja activa configurada que cubre la hora indicada, o None."""
    hora_ref = hora if hora is not None else timezone.localtime().time()
    return (
        TopeCapacidadSede.objects.filter(
            sede=sede,
            activo=True,
            hora_inicio__lte=hora_ref,
            hora_fin__gt=hora_ref,
        )
        .order_by("hora_inicio")
        .first()
    )


def contar_pedidos_activos(sede: Sede) -> int:
    """Cuenta los pedidos simultáneos activos en cocina para una sede."""
    return Pedido.objects.filter(
        sede=sede,
        estado_pedido__in=ESTADOS_CARGA_COCINA,
    ).count()


def evaluar_capacidad_sede(sede: Sede, hora=None) -> dict:
    """Evalúa la ocupación actual frente al tope de la franja activa."""
    hora_ref = hora if hora is not None else timezone.localtime().time()
    franja = obtener_franja_activa(sede, hora=hora_ref)
    pedidos_activos = contar_pedidos_activos(sede)

    if franja is None:
        return {
            "sede_id": sede.id_sede,
            "nombre_sede": sede.nombre_sede,
            "tiene_tope": False,
            "franja_actual": None,
            "pedidos_activos": pedidos_activos,
            "max_pedidos_simultaneos": None,
            "cupos_disponibles": None,
            "porcentaje_ocupacion": 0.0,
            "disponible": True,
            "bloqueada": False,
            "alerta_umbral": False,
        }

    max_pedidos = franja.max_pedidos_simultaneos
    cupos_disponibles = max(max_pedidos - pedidos_activos, 0)
    porcentaje = round((pedidos_activos / max_pedidos) * 100.0, 2) if max_pedidos > 0 else 100.0
    disponible = pedidos_activos < max_pedidos
    alerta_umbral = porcentaje >= franja.umbral_alerta_porcentaje

    return {
        "sede_id": sede.id_sede,
        "nombre_sede": sede.nombre_sede,
        "tiene_tope": True,
        "franja_actual": {
            "id": franja.id,
            "nombre_franja": franja.nombre_franja,
            "hora_inicio": franja.hora_inicio.strftime("%H:%M:%S"),
            "hora_fin": franja.hora_fin.strftime("%H:%M:%S"),
            "max_pedidos_simultaneos": max_pedidos,
            "umbral_alerta_porcentaje": franja.umbral_alerta_porcentaje,
        },
        "pedidos_activos": pedidos_activos,
        "max_pedidos_simultaneos": max_pedidos,
        "cupos_disponibles": cupos_disponibles,
        "porcentaje_ocupacion": porcentaje,
        "disponible": disponible,
        "bloqueada": not disponible,
        "alerta_umbral": alerta_umbral,
    }


def sugerir_alternativas(sede_saturada: Sede, hora=None) -> dict:
    """
    Sugiere sedes alternativas disponibles en horario y próximas franjas horarias
    habilitadas en la misma sede (HU-E3).
    """
    hora_ref = hora if hora is not None else timezone.localtime().time()

    # 1. Sedes alternativas en horario y con capacidad disponible
    sedes_alternativas = []
    otras_sedes = Sede.objects.exclude(pk=sede_saturada.pk).select_related("ciudad")
    for otra in otras_sedes:
        if not otra.esta_en_horario(hora_ref):
            continue
        estado_otra = evaluar_capacidad_sede(otra, hora=hora_ref)
        if estado_otra["disponible"]:
            sedes_alternativas.append(
                {
                    "id_sede": otra.id_sede,
                    "nombre_sede": otra.nombre_sede,
                    "barrio_sede": otra.barrio_sede,
                    "direccion": otra.direccion,
                    "misma_ciudad": otra.ciudad_id == sede_saturada.ciudad_id,
                    "pedidos_activos": estado_otra["pedidos_activos"],
                    "cupos_disponibles": estado_otra["cupos_disponibles"],
                    "porcentaje_ocupacion": estado_otra["porcentaje_ocupacion"],
                }
            )

    sedes_alternativas.sort(
        key=lambda item: (
            not item["misma_ciudad"],
            item["porcentaje_ocupacion"],
            item["pedidos_activos"],
            item["id_sede"],
        )
    )

    # 2. Próximas franjas disponibles hoy en la misma sede
    proximas_franjas = []
    franja_actual = obtener_franja_activa(sede_saturada, hora=hora_ref)
    franjas_posteriores = TopeCapacidadSede.objects.filter(
        sede=sede_saturada,
        activo=True,
        hora_inicio__gt=hora_ref,
    ).order_by("hora_inicio")

    for franja in franjas_posteriores:
        if franja.hora_inicio < sede_saturada.horario_atencion_cierre:
            proximas_franjas.append(
                {
                    "id": franja.id,
                    "nombre_franja": franja.nombre_franja,
                    "hora_inicio": franja.hora_inicio.strftime("%H:%M:%S"),
                    "hora_fin": franja.hora_fin.strftime("%H:%M:%S"),
                    "max_pedidos_simultaneos": franja.max_pedidos_simultaneos,
                }
            )

    # Si después de terminar la franja actual aún queda horario de atención sin otra franja inmediata,
    # sugerimos el bloque posterior al cierre de la franja saturada.
    if (
        not proximas_franjas
        and franja_actual is not None
        and franja_actual.hora_fin < sede_saturada.horario_atencion_cierre
    ):
        proximas_franjas.append(
            {
                "id": None,
                "nombre_franja": "Siguiente franja disponible",
                "hora_inicio": franja_actual.hora_fin.strftime("%H:%M:%S"),
                "hora_fin": sede_saturada.horario_atencion_cierre.strftime("%H:%M:%S"),
                "max_pedidos_simultaneos": None,
            }
        )

    return {
        "sedes_alternativas": sedes_alternativas,
        "proximas_franjas": proximas_franjas,
    }


def validar_capacidad_o_bloquear(sede: Sede, hora=None) -> dict:
    """
    Verifica si la sede tiene cupo disponible en la franja actual.
    Si alcanzó o superó el tope, bloquea la creación del pedido y adjunta
    las sedes o franjas alternativas disponibles (HU-E3).
    """
    hora_ref = hora if hora is not None else timezone.localtime().time()
    estado = evaluar_capacidad_sede(sede, hora=hora_ref)
    if not estado["disponible"]:
        alternativas = sugerir_alternativas(sede, hora=hora_ref)
        franja = estado["franja_actual"]
        mensaje = (
            f"La sede '{sede.nombre_sede}' alcanzó su capacidad máxima de "
            f"{franja['max_pedidos_simultaneos']} pedidos simultáneos en la franja "
            f"'{franja['nombre_franja']}' ({franja['hora_inicio'][:5]}-{franja['hora_fin'][:5]}). "
            "Selecciona una sede o franja horaria alternativa."
        )
        raise CapacidadAlcanzadaError(
            {
                "codigo": "capacidad_alcanzada",
                "sede": mensaje,
                "detail": mensaje,
                "franja_actual": franja,
                "pedidos_activos": estado["pedidos_activos"],
                "alternativas": alternativas,
            }
        )
    return estado
