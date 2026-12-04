"""Servicio de validación, combos y control de cupos diarios (HU-B16, HU-E10)."""

from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import Cliente, Pedido, Producto, Promocion, Sede, UsoPromocion


def contar_usos_del_dia(promocion: Promocion, fecha=None) -> int:
    """
    Contabiliza los usos vigentes de una promoción en una fecha específica.
    Excluye pedidos cancelados para liberar cupos.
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


def _normalizar_items(items) -> dict[int, int]:
    """Convierte una lista de items [{'producto_id': int, 'cantidad': int}] en mapa {id: cant}."""
    if not items:
        return {}
    cantidades: dict[int, int] = {}
    for item in items:
        pid = item.get("producto_id") or getattr(item.get("producto"), "pk", None)
        cant = int(item.get("cantidad", 0))
        if pid and cant > 0:
            cantidades[int(pid)] = cantidades.get(int(pid), 0) + cant
    return cantidades


def validar_regla_combinacion(codigos: list[str]) -> None:
    """
    Regla de combinación (HU-B16): solo se permite una estrategia promocional
    por pedido (las promociones y combos no son acumulables entre sí).
    """
    limpios = [c.strip().upper() for c in codigos if c and c.strip()]
    if len(limpios) > 1:
        raise serializers.ValidationError(
            {
                "codigo_promocion": (
                    "Las promociones y combos no son acumulables entre sí. "
                    "Aplica únicamente un código por pedido."
                )
            }
        )


def calcular_descuento(
    promocion: Promocion,
    subtotal: Decimal,
    items=None,
    productos_map: dict[int, Producto] | None = None,
) -> Decimal:
    """
    Calcula el descuento exacto según el tipo de estrategia y beneficio:
    - Promoción (porcentaje / monto_fijo): aplica sobre el subtotal del pedido.
    - Combo (precio_combo / porcentaje / monto_fijo): aplica sobre el valor de los
      productos requeridos por el combo.
    """
    subtotal_dec = Decimal(str(subtotal))
    if subtotal_dec <= 0:
        return Decimal("0.00")

    if promocion.tipo_estrategia == Promocion.TipoEstrategia.COMBO:
        componentes = list(promocion.productos_combo.select_related("producto").all())
        if not componentes:
            raise serializers.ValidationError(
                {"codigo_promocion": "Este combo no tiene productos configurados."}
            )

        items_pedido = _normalizar_items(items)
        if items_pedido:
            for comp in componentes:
                if items_pedido.get(comp.producto_id, 0) < comp.cantidad:
                    raise serializers.ValidationError(
                        {
                            "codigo_promocion": (
                                f"El combo '{promocion.nombre}' requiere al menos "
                                f"{comp.cantidad}x {comp.producto.nombre_producto} en el pedido."
                            )
                        }
                    )

        valor_regular_combo = Decimal("0.00")
        for comp in componentes:
            prod = (
                productos_map.get(comp.producto_id)
                if productos_map
                else comp.producto
            ) or comp.producto
            valor_regular_combo += prod.precio_venta * comp.cantidad

        base_calculo = min(valor_regular_combo, subtotal_dec)
        if promocion.tipo_descuento == Promocion.TipoDescuento.PRECIO_COMBO:
            descuento = max(Decimal("0.00"), base_calculo - promocion.valor_descuento)
        elif promocion.tipo_descuento == Promocion.TipoDescuento.PORCENTAJE:
            descuento = (
                base_calculo * promocion.valor_descuento / Decimal("100")
            ).quantize(Decimal("0.01"))
        else:
            descuento = promocion.valor_descuento.quantize(Decimal("0.01"))

        return min(descuento.quantize(Decimal("0.01")), subtotal_dec)

    # Estrategia tipo Promoción general
    if promocion.tipo_descuento == Promocion.TipoDescuento.PORCENTAJE:
        descuento = (
            subtotal_dec * promocion.valor_descuento / Decimal("100")
        ).quantize(Decimal("0.01"))
    elif promocion.tipo_descuento == Promocion.TipoDescuento.MONTO_FIJO:
        descuento = promocion.valor_descuento.quantize(Decimal("0.01"))
    else:
        descuento = max(Decimal("0.00"), subtotal_dec - promocion.valor_descuento)

    return min(descuento.quantize(Decimal("0.01")), subtotal_dec)


def validar_promocion_para_pedido(
    codigo: str,
    sede: Sede,
    subtotal: Decimal,
    fecha=None,
    lock: bool = False,
    items=None,
    productos_map: dict[int, Producto] | None = None,
) -> tuple[Promocion, Decimal, int]:
    """
    Valida existencia, estado, vigencia, sede, reglas de combo y cupo diario.
    Retorna: (promocion, descuento_calculado, cupos_restantes_antes_de_usar)
    """
    codigo_norm = (codigo or "").strip().upper()
    if not codigo_norm:
        raise serializers.ValidationError(
            {"codigo_promocion": "Ingresa un código de promoción o combo válido."}
        )

    if "," in codigo_norm or ";" in codigo_norm:
        validar_regla_combinacion([c for c in codigo_norm.replace(";", ",").split(",")])

    qs = Promocion.objects.prefetch_related("productos_combo__producto")
    if lock:
        qs = qs.select_for_update()

    promocion = qs.filter(codigo__iexact=codigo_norm).first()
    if promocion is None:
        raise serializers.ValidationError(
            {"codigo_promocion": "El código de promoción o combo no existe."}
        )

    if not promocion.activo:
        raise serializers.ValidationError(
            {"codigo_promocion": "Esta promoción o combo no se encuentra activo."}
        )

    fecha_ref = fecha or timezone.localdate()
    if not (promocion.fecha_inicio <= fecha_ref <= promocion.fecha_fin):
        raise serializers.ValidationError(
            {"codigo_promocion": "Esta promoción o combo no está vigente en la fecha actual."}
        )

    if promocion.sede_id is not None and sede is not None and promocion.sede_id != sede.pk:
        raise serializers.ValidationError(
            {"codigo_promocion": "Esta promoción o combo no aplica para la sede seleccionada."}
        )

    usos_hoy = contar_usos_del_dia(promocion, fecha=fecha_ref)
    if usos_hoy >= promocion.cupo_maximo_diario:
        raise serializers.ValidationError(
            {
                "codigo_promocion": (
                    f"'{promocion.nombre}' ya alcanzó su cupo máximo diario "
                    f"({promocion.cupo_maximo_diario} usos)."
                )
            }
        )

    descuento = calcular_descuento(
        promocion,
        subtotal,
        items=items,
        productos_map=productos_map,
    )
    cupos_restantes = promocion.cupo_maximo_diario - usos_hoy
    return promocion, descuento, cupos_restantes


def registrar_uso_promocion(
    promocion: Promocion,
    pedido: Pedido,
    cliente: Cliente,
    descuento: Decimal,
    fecha=None,
) -> UsoPromocion:
    """Persiste el uso de la promoción/combo vinculado al pedido."""
    fecha_ref = fecha or timezone.localdate()
    return UsoPromocion.objects.create(
        promocion=promocion,
        pedido=pedido,
        cliente=cliente,
        fecha_uso=fecha_ref,
        descuento_aplicado=descuento,
    )