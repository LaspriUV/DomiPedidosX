"""Servicio de notificaciones por correo e in-app para pedidos y repartidores (HU-G2, HU-G4)."""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from order_entry.models import CLIENTE_FINAL_CORREO

from .models import CredencialCliente, Notificacion, Pedido

logger = logging.getLogger(__name__)

ESTADOS_CORREO_CLIENTE = {
    Pedido.Estado.PREPARANDO: {
        "asunto": "Tu pedido #{id_pedido} está en preparación — DomiPedidosX",
        "titulo": "Pedido #{id_pedido} en preparación",
        "intro": "Cocina ha iniciado la preparación de tu pedido en {sede}.",
    },
    Pedido.Estado.ENTREGADO: {
        "asunto": "Tu pedido #{id_pedido} ha sido entregado — DomiPedidosX",
        "titulo": "Pedido #{id_pedido} entregado",
        "intro": "Tu pedido de {sede} fue marcado como entregado. ¡Buen provecho!",
    },
}


def construir_resumen_productos(pedido: Pedido) -> str:
    detalles = list(pedido.detalles.select_related("producto").all())
    if not detalles:
        return "- Sin detalle de productos registrado"
    return "\n".join(
        f"- {d.cantidad}x {d.producto.nombre_producto} (${d.precio_unitario_aplicado})"
        for d in detalles
    )


def extraer_detalle_despacho(pedido: Pedido) -> dict:
    """Extrae los campos requeridos por el repartidor (HU-G4)."""
    registro = getattr(pedido, "registro_entrada", None)
    cliente_nombre = (
        (registro.contacto_nombre if registro else "")
        or pedido.cliente.nombre_completo
    )
    telefono = (
        (registro.contacto_telefono if registro else "")
        or pedido.cliente.telefono_cliente
        or "No registrado"
    )
    metodo_pago = (
        registro.get_metodo_pago_display()
        if registro and registro.metodo_pago
        else "No especificado"
    )
    barrio = (
        (pedido.cliente.referencia_direccion or "").strip()
        or pedido.sede.barrio_sede
    )
    observacion = (pedido.notas_cliente or "").strip() or "Sin observaciones"
    return {
        "numero_pedido": pedido.id_pedido,
        "direccion": pedido.direccion_entrega or "Recogida en mostrador",
        "barrio": barrio,
        "cliente": cliente_nombre,
        "pago": metodo_pago,
        "observacion": observacion,
        "telefono": telefono,
    }


def enviar_correo_cambio_estado(pedido: Pedido, estado_nuevo: str, timestamp=None) -> bool:
    """
    Envía correo al cliente cuando su pedido pasa a 'Preparando' o 'Entregado' (HU-G2).
    Retorna True si se despachó el correo, False si se omitió o falló el transporte.
    """
    plantilla = ESTADOS_CORREO_CLIENTE.get(estado_nuevo)
    if plantilla is None:
        return False

    correo = (pedido.cliente.correo_cliente or "").strip().lower()
    if not correo or correo == CLIENTE_FINAL_CORREO:
        return False

    fecha_ref = timezone.localtime(timestamp or timezone.now())
    sede_nombre = pedido.sede.nombre_sede
    asunto = plantilla["asunto"].format(id_pedido=pedido.id_pedido)
    intro = plantilla["intro"].format(sede=sede_nombre)
    productos_txt = construir_resumen_productos(pedido)

    cuerpo = (
        f"Hola {pedido.cliente.nombre_completo},\n\n"
        f"{intro}\n\n"
        f"Número de pedido: #{pedido.id_pedido}\n"
        f"Estado actual: {estado_nuevo}\n"
        f"Sede: {sede_nombre}\n"
        f"Dirección de entrega: {pedido.direccion_entrega or 'Recogida en sede'}\n"
        f"Fecha y hora: {fecha_ref:%Y-%m-%d %H:%M}\n\n"
        f"Detalle:\n{productos_txt}\n\n"
        "Gracias por pedir en DomiPedidosX."
    )

    # Notificación in-app para trazabilidad del cliente
    try:
        credencial = CredencialCliente.objects.select_related("usuario").get(
            cliente=pedido.cliente
        )
        Notificacion.objects.create(
            usuario=credencial.usuario,
            pedido=pedido,
            tipo="cambio_estado_pedido",
            titulo=plantilla["titulo"].format(id_pedido=pedido.id_pedido),
            mensaje=intro,
        )
    except CredencialCliente.DoesNotExist:
        pass

    try:
        send_mail(
            subject=asunto,
            message=cuerpo,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[correo],
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception(
            "Error al enviar correo de cambio de estado (pedido=%s, estado=%s)",
            pedido.id_pedido,
            estado_nuevo,
        )
        return False


def _on_pedido_estado_cambiado(sender, pedido, estado_nuevo, timestamp=None, **kwargs):
    enviar_correo_cambio_estado(pedido, estado_nuevo, timestamp=timestamp)


def notificar_asignacion_repartidor(pedido: Pedido, repartidor) -> Notificacion | None:
    """
    Crea notificación in-app detallada y envía correo al repartidor asignado (HU-G4).
    """
    if not repartidor or not repartidor.usuario_id:
        return None

    detalle = extraer_detalle_despacho(pedido)
    titulo = f"Nuevo pedido asignado #{detalle['numero_pedido']}"
    mensaje = (
        f"Pedido #{detalle['numero_pedido']} asignado para entrega.\n"
        f"Dirección: {detalle['direccion']} (Barrio: {detalle['barrio']})\n"
        f"Cliente: {detalle['cliente']} | Teléfono: {detalle['telefono']}\n"
        f"Pago: {detalle['pago']} | Observación: {detalle['observacion']}"
    )

    notificacion = Notificacion.objects.create(
        usuario=repartidor.usuario,
        pedido=pedido,
        tipo="asignacion_pedido",
        titulo=titulo,
        mensaje=mensaje,
    )

    correo_rep = (getattr(repartidor.usuario, "email", "") or "").strip()
    if correo_rep:
        productos_txt = construir_resumen_productos(pedido)
        cuerpo = (
            f"Hola {repartidor.nombre_repartidor},\n\n"
            f"Se te ha asignado un nuevo pedido para despacho inmediato:\n\n"
            f"Número de pedido: #{detalle['numero_pedido']}\n"
            f"Sede: {pedido.sede.nombre_sede}\n"
            f"Dirección: {detalle['direccion']}\n"
            f"Barrio: {detalle['barrio']}\n"
            f"Cliente: {detalle['cliente']}\n"
            f"Teléfono: {detalle['telefono']}\n"
            f"Método de pago: {detalle['pago']}\n"
            f"Observaciones: {detalle['observacion']}\n\n"
            f"Productos:\n{productos_txt}\n\n"
            "Ingresa a tu panel de repartidor en DomiPedidosX para gestionar la entrega."
        )
        try:
            send_mail(
                subject=f"{titulo} — DomiPedidosX",
                message=cuerpo,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[correo_rep],
                fail_silently=False,
            )
        except Exception:
            logger.exception(
                "Error al enviar correo de asignación al repartidor (pedido=%s, repartidor=%s)",
                pedido.id_pedido,
                repartidor.id_repartidor,
            )

    return notificacion
