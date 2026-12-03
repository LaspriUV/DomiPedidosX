"""Servicio de validación y control de cupos diarios de promociones (HU-E10)."""

from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import Cliente, Pedido, Promocion, Sede, UsoPromocion


def contar_usos_del_dia(promocion: Promocion, fecha=None) -> int:
    """
    Contabiliza los usos vigentes de una promoción en una fecha específica.
    Excluye pedidos cancelados para no bloquear cupos liberados.
    """
    fecha_ref = fecha or timezone.localdate()
    return (
        UsoPromocion.objects.filter(
            promocion=promocion,
            fecha_uso=fecha_ref,
        )
        .exclude(pedido__estado_pedido=Pedido.Estado.CANCELADO)
        .count()
    )


def calcular_descuento(promocion: Promocion, subtotal: Decimal) -> Decimal:
    """Calcula el valor del descuento sin superar el subtotal del pedido."""
    subtotal_dec = Decimal(str(subtotal))
    if subtotal_dec <= 0:
        return Decimal("0.00")

    if promocion.tipo_descuento == Promocion.TipoDescuento.PORCENTAJE:
        descuento = (subtotal_dec * promocion.valor_descuento / Decimal("100")).quantize(
            Decimal("0.01")
        )
    else:
        descuento = promocion.valor_descuento.quantize(Decimal("0.01"))

    return min(descuento, subtotal_dec)


def validar_promocion_para_pedido(
    codigo: str,
    sede: Sede,
    subtotal: Decimal,
    fecha=None,
    lock: bool = False,
) -> tuple[Promocion, Decimal, int]:
    """
    Valida existencia, estado, vigencia, sede y cupo máximo diario de una promoción (HU-E10).
    Si `lock=True`, bloquea la fila de la promoción con `select_for_update()` para evitar
    condiciones de carrera en pedidos concurrentes.

    Retorna: (promocion, descuento_calculado, cupos_restantes_antes_de_usar)
    """
    codigo_norm = (codigo or "").strip().upper()
    if not codigo_norm:
        raise serializers.ValidationError(
            {"codigo_promocion": "Ingresa un código de promoción válido."}
        )

    qs = Promocion.objects.all()
    if lock:
        qs = qs.select_for_update()

    promocion = qs.filter(codigo__iexact=codigo_norm).first()
    if promocion is None:
        raise serializers.ValidationError(
            {"codigo_promocion": "El código de promoción no existe."}
        )

    if not promocion.activo:
        raise serializers.ValidationError(
            {"codigo_promocion": "Esta promoción no se encuentra activa."}
        )

    fecha_ref = fecha or timezone.localdate()
    if not (promocion.fecha_inicio <= fecha_ref <= promocion.fecha_fin):
        raise serializers.ValidationError(
            {"codigo_promocion": "Esta promoción no está vigente en la fecha actual."}
        )

    if promocion.sede_id is not None and sede is not None and promocion.sede_id != sede.pk:
        raise serializers.ValidationError(
            {"codigo_promocion": "Esta promoción no aplica para la sede seleccionada."}
        )

    usos_hoy = contar_usos_del_dia(promocion, fecha=fecha_ref)
    if usos_hoy >= promocion.cupo_maximo_diario:
        raise serializers.ValidationError(
            {
                "codigo_promocion": (
                    f"La promoción '{promocion.nombre}' ya alcanzó su cupo máximo diario "
                    f"({promocion.cupo_maximo_diario} usos)."
                )
            }
        )

    descuento = calcular_descuento(promocion, subtotal)
    cupos_restantes = promocion.cupo_maximo_diario - usos_hoy
    return promocion, descuento, cupos_restantes


def registrar_uso_promocion(
    promocion: Promocion,
    pedido: Pedido,
    cliente: Cliente,
    descuento: Decimal,
    fecha=None,
) -> UsoPromocion:
    """Persiste el uso de la promoción vinculado al pedido para el conteo diario."""
    fecha_ref = fecha or timezone.localdate()
    return UsoPromocion.objects.create(
        promocion=promocion,
        pedido=pedido,
        cliente=cliente,
        fecha_uso=fecha_ref,
        descuento_aplicado=descuento,
    )
