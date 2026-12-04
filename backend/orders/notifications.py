"""Servicio de notificaciones por correo e in-app para pedidos y repartidores (HU-G2, HU-G4)."""

from datetime import datetime
from decimal import Decimal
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
    Pedido.Estado.CANCELADO: {
        "asunto": "Tu pedido #{id_pedido} ha sido cancelado — DomiPedidosX",
        "titulo": "Pedido #{id_pedido} cancelado",
        "intro": (
            "Te confirmamos que tu pedido en {sede} ha sido cancelado y "
            "anulado correctamente."
        ),
    },
}

def formatear_moneda(valor: Decimal) -> str:
    return f"${valor:,.2f}"


def _fecha_local(fecha: datetime) -> datetime:
    if timezone.is_naive(fecha):
        fecha = timezone.make_aware(fecha)
    return timezone.localtime(fecha)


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

    fecha_ref = _fecha_local(timestamp or timezone.now())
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


def calcular_resumen_financiero(pedido: Pedido) -> dict:
    """Calcula subtotal de productos, descuento, domicilio y total del pedido."""
    detalles = list(pedido.detalles.select_related("producto").all())
    subtotal = Decimal("0.00")
    for d in detalles:
        linea = (
            d.subtotal_linea
            if d.subtotal_linea is not None
            else (d.precio_unitario_aplicado * d.cantidad)
        )
        subtotal += linea

    uso_promo = getattr(pedido, "uso_promocion", None)
    descuento = (
        uso_promo.descuento_aplicado
        if uso_promo is not None and uso_promo.descuento_aplicado
        else Decimal("0.00")
    )
    tarifa_domicilio = pedido.tarifa_domicilio or Decimal("0.00")
    total = max(Decimal("0.00"), subtotal - descuento) + tarifa_domicilio

    return {
        "detalles": detalles,
        "subtotal": subtotal,
        "descuento": descuento,
        "tarifa_domicilio": tarifa_domicilio,
        "total": total,
    }


def construir_resumen_productos(pedido: Pedido, detalles=None) -> str:
    if detalles is None:
        detalles = list(pedido.detalles.select_related("producto").all())
    if not detalles:
        return "- Sin detalle de productos registrado"
    return "\n".join(
        f"- {d.cantidad}x {d.producto.nombre_producto} "
        f"({formatear_moneda(d.precio_unitario_aplicado)} c/u) = "
        f"{formatear_moneda(d.subtotal_linea if d.subtotal_linea is not None else d.precio_unitario_aplicado * d.cantidad)}"
        for d in detalles
    )


def _crear_notificacion_cliente(pedido: Pedido, tipo: str, titulo: str, mensaje: str) -> None:
    try:
        credencial = CredencialCliente.objects.select_related("usuario").get(
            cliente=pedido.cliente
        )
        Notificacion.objects.create(
            usuario=credencial.usuario,
            pedido=pedido,
            tipo=tipo,
            titulo=titulo,
            mensaje=mensaje,
        )
    except CredencialCliente.DoesNotExist:
        pass


def enviar_correo_confirmacion_pedido(pedido: Pedido) -> bool:
    """
    HU-G1: Envía correo electrónico al cliente al confirmar la compra con el
    resumen de productos y el costo total del pedido.
    """
    pedido = (
        Pedido.objects.select_related("cliente", "sede")
        .prefetch_related("detalles__producto")
        .filter(pk=pedido.pk)
        .first()
    )
    if pedido is None or pedido.estado_pedido == Pedido.Estado.CANCELADO:
        return False

    correo = (pedido.cliente.correo_cliente or "").strip().lower()
    if not correo or correo == CLIENTE_FINAL_CORREO:
        return False

    fecha_ref = _fecha_local(pedido.fecha_hora_pedido or timezone.now())
    sede_nombre = pedido.sede.nombre_sede
    resumen = calcular_resumen_financiero(pedido)
    productos_txt = construir_resumen_productos(pedido, detalles=resumen["detalles"])

    lineas_totales = [f"Subtotal productos: {formatear_moneda(resumen['subtotal'])}"]
    if resumen["descuento"] > Decimal("0.00"):
        lineas_totales.append(f"Descuento aplicado: -{formatear_moneda(resumen['descuento'])}")
    lineas_totales.append(f"Costo de domicilio: {formatear_moneda(resumen['tarifa_domicilio'])}")
    lineas_totales.append(f"Total a pagar: {formatear_moneda(resumen['total'])}")
    totales_txt = "\n".join(lineas_totales)

    asunto = f"Confirmación de tu pedido #{pedido.id_pedido} — DomiPedidosX"
    cuerpo = (
        f"Hola {pedido.cliente.nombre_completo},\n\n"
        f"¡Gracias por tu compra! Hemos recibido y confirmado tu pedido en {sede_nombre}.\n\n"
        f"Número de pedido: #{pedido.id_pedido}\n"
        f"Estado: {pedido.estado_pedido}\n"
        f"Sede: {sede_nombre}\n"
        f"Dirección de entrega: {pedido.direccion_entrega or 'Recogida en sede'}\n"
        f"Fecha y hora: {fecha_ref:%Y-%m-%d %H:%M}\n\n"
        f"Resumen de productos:\n{productos_txt}\n\n"
        f"Resumen de costos:\n{totales_txt}\n\n"
        "Te avisaremos cuando cocina inicie la preparación de tu orden.\n"
        "Equipo DomiPedidosX."
    )

    _crear_notificacion_cliente(
        pedido=pedido,
        tipo="confirmacion_pedido",
        titulo=f"Pedido #{pedido.id_pedido} confirmado",
        mensaje=(
            f"Tu pedido #{pedido.id_pedido} en {sede_nombre} fue confirmado "
            f"por un total de {formatear_moneda(resumen['total'])}."
        ),
    )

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
            "Error al enviar correo de confirmación de pedido (pedido=%s)",
            pedido.id_pedido,
        )
        return False


def enviar_correo_cambio_estado(pedido: Pedido, estado_nuevo: str, timestamp=None) -> bool:
    """
    Envía correo al cliente cuando su pedido pasa a 'Preparando', 'Entregado' (HU-G2)
    o 'Cancelado' (HU-G3).
    """
    plantilla = ESTADOS_CORREO_CLIENTE.get(estado_nuevo)
    if plantilla is None:
        return False

    correo = (pedido.cliente.correo_cliente or "").strip().lower()
    if not correo or correo == CLIENTE_FINAL_CORREO:
        return False

    fecha_ref = _fecha_local(timestamp or timezone.now())
    sede_nombre = pedido.sede.nombre_sede
    asunto = plantilla["asunto"].format(id_pedido=pedido.id_pedido)
    intro = plantilla["intro"].format(sede=sede_nombre)
    resumen = calcular_resumen_financiero(pedido)
    productos_txt = construir_resumen_productos(pedido, detalles=resumen["detalles"])

    bloque_extra = ""
    if estado_nuevo == Pedido.Estado.CANCELADO:
        bloque_extra = (
            f"Total de la orden anulada: {formatear_moneda(resumen['total'])}\n"
            "No se continuará con la preparación ni el despacho de este pedido.\n\n"
        )

    cuerpo = (
        f"Hola {pedido.cliente.nombre_completo},\n\n"
        f"{intro}\n\n"
        f"Número de pedido: #{pedido.id_pedido}\n"
        f"Estado actual: {estado_nuevo}\n"
        f"Sede: {sede_nombre}\n"
        f"Dirección de entrega: {pedido.direccion_entrega or 'Recogida en sede'}\n"
        f"Fecha y hora: {fecha_ref:%Y-%m-%d %H:%M}\n\n"
        f"Detalle:\n{productos_txt}\n\n"
        f"{bloque_extra}"
        "Gracias por usar DomiPedidosX."
    )

    _crear_notificacion_cliente(
        pedido=pedido,
        tipo=(
            "cancelacion_pedido"
            if estado_nuevo == Pedido.Estado.CANCELADO
            else "cambio_estado_pedido"
        ),
        titulo=plantilla["titulo"].format(id_pedido=pedido.id_pedido),
        mensaje=intro,
    )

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