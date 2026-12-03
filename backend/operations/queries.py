"""Consultas de lectura de F1–F4. Importes históricos, sin unir filas que dupliquen ventas."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import (DecimalField, ExpressionWrapper, F, FloatField,
                             OuterRef, Prefetch, Subquery, Sum, Value)
from django.db.models.functions import ACos, Cast, Coalesce, Cos, Greatest, Least, Radians, Sin
from django.utils import timezone

from orders.models import DetallePedido, HistorialEstadoPedido, Pedido


MONEY = DecimalField(max_digits=18, decimal_places=2)


def day_bounds(day):
    tz = timezone.get_current_timezone()
    return (timezone.make_aware(datetime.combine(day, time.min), tz),
            timezone.make_aware(datetime.combine(day + timedelta(days=1), time.min), tz))


def order_queryset():
    amount = Coalesce('subtotal_linea', ExpressionWrapper(
        F('cantidad') * F('precio_unitario_aplicado'), output_field=MONEY))
    totals = DetallePedido.objects.filter(pedido_id=OuterRef('pk')).order_by().values('pedido_id').annotate(
        amount=Sum(amount)).values('amount')
    delivered = HistorialEstadoPedido.objects.filter(pedido_id=OuterRef('pk'), estado_nuevo=Pedido.Estado.ENTREGADO).order_by('fecha_hora', 'pk')
    return Pedido.objects.select_related('sede', 'cliente', 'repartidor', 'registro_entrada', 'ubicacion_entrega').annotate(
        total=Coalesce(Subquery(totals), Value(Decimal('0.00')), output_field=MONEY),
        entregado_en=Subquery(delivered.values('fecha_hora')[:1]),
    )


def with_details(qs):
    return qs.prefetch_related(Prefetch('detalles', queryset=DetallePedido.objects.select_related('producto').order_by('pk')),
                              Prefetch('historial_estados', queryset=HistorialEstadoPedido.objects.order_by('fecha_hora', 'pk')))


def in_zone(qs, zone):
    # Gran círculo sobre las coordenadas guardadas con el pedido, sin PostGIS.
    lat = Radians(Cast('ubicacion_entrega__latitud', FloatField()))
    lon = Radians(Cast('ubicacion_entrega__longitud', FloatField()))
    center_lat, center_lon = Radians(Value(float(zone.latitud))), Radians(Value(float(zone.longitud)))
    cosine = Sin(lat) * Sin(center_lat) + Cos(lat) * Cos(center_lat) * Cos(lon - center_lon)
    distance = ExpressionWrapper(6371.0088 * ACos(Least(Value(1.0), Greatest(Value(-1.0), cosine))), output_field=FloatField())
    return qs.filter(sede=zone.sede, ubicacion_entrega__latitud__isnull=False,
                     ubicacion_entrega__longitud__isnull=False).annotate(distancia_zona=distance).filter(distancia_zona__lte=float(zone.radio_km))
