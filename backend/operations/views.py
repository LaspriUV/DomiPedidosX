from decimal import Decimal

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Concat, Replace
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from order_entry.models import CLIENTE_FINAL_CORREO
from order_entry.serializers import PedidoPersonalSerializer
from orders.models import Cliente, Pedido, Repartidor, Sede
from orders.permissions import IsAdministrator
from service_rules.availability import dentro_de_zona
from service_rules.models import ConfiguracionServicio, ZonaCobertura
from .queries import day_bounds, in_zone, order_queryset, with_details
from .serializers import DashboardInput, KitchenInput, SearchInput


def inputs(cls, request):
    serializer = cls(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def page(queryset, number, serialize):
    count = queryset.count()
    rows = list(queryset[(number - 1) * 25:number * 25])
    return {'count': count, 'pagina': number, 'tamano_pagina': 25,
            'paginas': max(1, (count + 24) // 25), 'results': serialize(rows)}


def customer_data(customer):
    return {'id_cliente': customer.pk, 'nombre': customer.nombre_completo,
            'telefono': customer.telefono_cliente, 'extension': customer.extension_telefonica,
            'correo': customer.correo_cliente, 'direccion': customer.direccion_residencia}


def order_rows(orders):
    zones = list(ZonaCobertura.objects.filter(sede_id__in={p.sede_id for p in orders}).order_by('nombre', 'pk'))
    results = []
    for order in orders:
        record, location = getattr(order, 'registro_entrada', None), getattr(order, 'ubicacion_entrega', None)
        results.append({
            'id_pedido': order.pk, 'fecha': order.fecha_hora_pedido, 'estado': order.estado_pedido,
            'sede': order.sede_id, 'sede_nombre': order.sede.nombre_sede,
            'cliente_nombre': (record.contacto_nombre if record else '') or order.cliente.nombre_completo,
            'cliente_final': bool(record and record.cliente_final),
            'total': f'{order.total:.2f}',
            'repartidor_nombre': f'{order.repartidor.nombre_repartidor} {order.repartidor.apellido_repartidor}' if order.repartidor else None,
            'zonas': [z.nombre for z in zones if location and z.sede_id == order.sede_id and dentro_de_zona(z, location.latitud, location.longitud)],
        })
    return results


class AdminReadView(APIView):
    permission_classes = [IsAdministrator]


class SearchOptionsView(AdminReadView):
    def get(self, request):
        return Response({
            'sedes': list(Sede.objects.order_by('nombre_sede', 'pk').values('id_sede', 'nombre_sede', 'activa')),
            'estados': list(Pedido.Estado.values),
            'repartidores': [{'id': r.pk, 'nombre': f'{r.nombre_repartidor} {r.apellido_repartidor}', 'sede': r.sede_id}
                             for r in Repartidor.objects.order_by('nombre_repartidor', 'pk')],
            'zonas': list(ZonaCobertura.objects.order_by('nombre', 'pk').values('id', 'nombre', 'sede_id', 'activa')),
            'hoy': timezone.localdate(), 'zona_horaria': str(timezone.get_current_timezone()),
        })


class DashboardView(AdminReadView):
    def get(self, request):
        data = inputs(DashboardInput, request)
        day = data.get('fecha', timezone.localdate())
        start, end = day_bounds(day)
        orders = order_queryset().filter(fecha_hora_pedido__gte=start, fecha_hora_pedido__lt=end)
        if data.get('sede'):
            orders = orders.filter(sede=data['sede'])
        summary = orders.aggregate(pedidos=Count('pk'), cancelaciones=Count('pk', filter=Q(estado_pedido=Pedido.Estado.CANCELADO)))
        delivered = orders.filter(estado_pedido=Pedido.Estado.ENTREGADO)
        summary['ventas'] = f"{delivered.aggregate(importe=Sum('total'))['importe'] or Decimal('0.00'):.2f}"
        timed = delivered.filter(entregado_en__gte=F('fecha_hora_pedido'))
        duration = timed.aggregate(promedio=Avg(ExpressionWrapper(F('entregado_en') - F('fecha_hora_pedido'), output_field=DurationField())))['promedio']
        summary['tiempo_promedio_minutos'] = round(duration.total_seconds() / 60, 1) if duration is not None else None
        summary['entregados_con_tiempo'] = timed.count()
        summary['entregados_sin_tiempo'] = delivered.count() - timed.count()
        return Response({'fecha': day, 'zona_horaria': str(timezone.get_current_timezone()),
                         'actualizado_en': timezone.now(), **summary})


class KitchenOccupancyView(AdminReadView):
    def get(self, request):
        branch = inputs(KitchenInput, request)['sede']
        config = ConfiguracionServicio.objects.filter(sede=branch).first()
        counts = dict(Pedido.objects.filter(sede=branch, estado_pedido__in=['Pendiente', 'Preparando']).values_list('estado_pedido').annotate(n=Count('pk')))
        pending, preparing = counts.get('Pendiente', 0), counts.get('Preparando', 0)
        total = pending + preparing
        capacity = config.capacidad_cocina if config else None
        return Response({'sede': branch.pk, 'nombre_sede': branch.nombre_sede, 'pendientes': pending,
                         'preparando': preparing, 'en_cocina': total, 'capacidad': capacity,
                         'porcentaje': round(total * 100 / capacity, 1) if capacity else None,
                         'saturada': capacity is not None and total >= capacity, 'actualizado_en': timezone.now()})


class OrderSearchView(AdminReadView):
    def get(self, request):
        data = inputs(SearchInput, request)
        qs = order_queryset()
        for key in ('sede', 'repartidor'):
            if data.get(key): qs = qs.filter(**{key: data[key]})
        if data.get('estado'): qs = qs.filter(estado_pedido=data['estado'])
        if data.get('desde'): qs = qs.filter(fecha_hora_pedido__gte=day_bounds(data['desde'])[0])
        if data.get('hasta'): qs = qs.filter(fecha_hora_pedido__lt=day_bounds(data['hasta'])[1])
        if data.get('zona'): qs = in_zone(qs, data['zona'])
        if data.get('q'):
            q = data['q'].strip().removeprefix('#')
            if q.upper().startswith('DX-'): q = q[3:]
            qs = qs.filter(pk=int(q)) if q.isascii() and q.isdigit() and len(q) < 16 else qs.none()
        return Response(page(qs.order_by('-fecha_hora_pedido', '-pk'), data['pagina'], order_rows))


class OrderDetailView(AdminReadView):
    def get(self, request, pk):
        order = get_object_or_404(with_details(order_queryset()), pk=pk)
        return Response({**PedidoPersonalSerializer(order).data, 'total': f'{order.total:.2f}',
                         'historial': [{'estado': h.estado_nuevo, 'fecha': h.fecha_hora} for h in order.historial_estados.all()]})


def customers():
    # CLIENTE-FINAL es un marcador compartido, no una persona con historial propio.
    return Cliente.objects.exclude(correo_cliente=CLIENTE_FINAL_CORREO)


class CustomerSearchView(AdminReadView):
    def get(self, request):
        data = inputs(SearchInput, request)
        qs = customers().annotate(nombre_busqueda=Concat('nombres', Value(' '), 'apellidos'))
        q = data.get('q', '').strip()
        if q:
            condition = Q(nombre_busqueda__icontains=q) | Q(correo_cliente__icontains=q) | Q(telefono_cliente__icontains=q)
            phone = ''.join(c for c in q if c.isdecimal())
            if phone and all(c.isdecimal() or c in ' +-().' for c in q):
                cleaned = F('telefono_cliente')
                for char in ' +-().': cleaned = Replace(cleaned, Value(char), Value(''))
                qs = qs.annotate(telefono_busqueda=cleaned)
                condition |= Q(telefono_busqueda__contains=phone)
            qs = qs.filter(condition)
        return Response(page(qs.order_by('nombres', 'apellidos', 'pk'), data['pagina'], lambda rows: [customer_data(c) for c in rows]))


class CustomerDetailView(AdminReadView):
    def get(self, request, pk):
        customer = get_object_or_404(customers(), pk=pk)
        return Response(customer_data(customer))


class CustomerOrdersView(AdminReadView):
    def get(self, request, pk):
        customer = get_object_or_404(customers(), pk=pk)
        data = inputs(SearchInput, request)
        qs = order_queryset().filter(cliente=customer).order_by('-fecha_hora_pedido', '-pk')
        return Response(page(qs, data['pagina'], order_rows))
