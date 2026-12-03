from math import asin, cos, radians, sin, sqrt

from rest_framework.exceptions import APIException

from orders.models import Pedido, Sede
from .models import ConfiguracionServicio, ZonaCobertura


class PedidoNoDisponible(APIException):
    status_code = 409
    default_code = "pedido_no_disponible"

    def __init__(self, result):
        # Conservar booleanos e IDs en el contrato, sin convertirlos a ErrorDetail.
        self.detail = result


def dentro_de_zona(zona, latitud, longitud):
    lat1, lat2 = radians(float(zona.latitud)), radians(float(latitud))
    delta = radians(float(longitud) - float(zona.longitud))
    value = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta / 2) ** 2
    distancia = 6371.0088 * 2 * asin(sqrt(min(1, max(0, value))))
    return distancia <= float(zona.radio_km)


def evaluar_sede(sede, latitud=None, longitud=None, *, domicilio=True):
    config = ConfiguracionServicio.objects.filter(sede=sede).first()
    cobertura = domicilio and bool(config and config.validar_cobertura)
    result = {
        "disponible": True, "codigo": "DISPONIBLE",
        "detail": "La sede puede recibir tu pedido.",
        "sede": sede.pk, "nombre_sede": sede.nombre_sede,
        "requiere_ubicacion": cobertura, "alternativas": [],
    }

    def rechazar(codigo, mensaje):
        return {**result, "disponible": False, "codigo": codigo, "detail": mensaje}

    if not sede.esta_en_horario():
        return rechazar("FUERA_DE_HORARIO", "La sede está fuera de su horario de atención.")
    if cobertura:
        zonas = list(ZonaCobertura.objects.filter(sede=sede, activa=True))
        if not zonas:
            return rechazar("COBERTURA_NO_CONFIGURADA", "Esta sede no tiene zonas de entrega habilitadas. Prueba otra sede.")
        if latitud is None or longitud is None:
            return rechazar("UBICACION_REQUERIDA", "Indica la ubicación de entrega para verificar la cobertura.")
        if not any(dentro_de_zona(zona, latitud, longitud) for zona in zonas):
            return rechazar("FUERA_DE_COBERTURA", "Tu dirección está fuera de la zona de cobertura de esta sede. No podemos entregar el pedido allí.")
    if config and config.max_pedidos_activos is not None:
        activos = Pedido.objects.filter(sede=sede).exclude(
            estado_pedido__in=[Pedido.Estado.ENTREGADO, Pedido.Estado.CANCELADO]
        ).count()
        if activos >= config.max_pedidos_activos:
            return rechazar("CAPACIDAD_ALCANZADA", "Esta sede alcanzó su capacidad de pedidos. Intenta más tarde o elige otra sede disponible.")
    return result


def disponibilidad(sede, latitud=None, longitud=None, *, domicilio=True):
    result = evaluar_sede(sede, latitud, longitud, domicilio=domicilio)
    if result["codigo"] in {"CAPACIDAD_ALCANZADA", "FUERA_DE_COBERTURA", "COBERTURA_NO_CONFIGURADA"}:
        for alternativa in Sede.objects.filter(ciudad=sede.ciudad).exclude(pk=sede.pk).order_by("nombre_sede", "pk"):
            # Solo sugerir sedes con cobertura comprobable para esta ubicación.
            if domicilio and not ConfiguracionServicio.objects.filter(sede=alternativa, validar_cobertura=True).exists():
                continue
            if evaluar_sede(alternativa, latitud, longitud, domicilio=domicilio)["disponible"]:
                result["alternativas"].append({"sede": alternativa.pk, "nombre_sede": alternativa.nombre_sede})
    return result


def validar_disponibilidad(sede, data):
    """Llamar dentro de atomic, con la fila Sede bloqueada antes de contar pedidos."""
    result = disponibilidad(sede, data.get("latitud_entrega"), data.get("longitud_entrega"),
                            domicilio=data.get("modalidad") != "mostrador")
    if not result["disponible"]:
        raise PedidoNoDisponible(result)
