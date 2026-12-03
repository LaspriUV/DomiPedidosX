"""Snapshot y eventos de D6. Se puede sustituir el productor conservando este contrato."""
import hashlib
import json
import logging
import time
from datetime import timedelta

from django.core.serializers.json import DjangoJSONEncoder
from django.db import close_old_connections, connection
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from order_entry.serializers import PedidoDetalleSerializer
from orders.models import Pedido
from service_rules.models import ConfiguracionServicio
from .queries import order_queryset, with_details

logger = logging.getLogger(__name__)
TERMINAL = {Pedido.Estado.ENTREGADO, Pedido.Estado.CANCELADO}
STREAM_SECONDS = 24
STREAM_INTERVAL = 1


def customer_order(user, pk):
    return get_object_or_404(with_details(order_queryset()), pk=pk, cliente__credencial__usuario=user)


def snapshot(order):
    history = list(order.historial_estados.all())
    record = getattr(order, 'registro_entrada', None)
    pickup = bool(record and record.modalidad == 'mostrador')
    stages = [{'estado': 'Pendiente', 'fecha': order.fecha_hora_pedido}]
    stages.extend({'estado': item.estado_nuevo, 'fecha': item.fecha_hora} for item in history)
    eta, source = order.tiempo_estimado_entrega, 'calculada'
    if not eta and order.estado_pedido not in TERMINAL:
        config = ConfiguracionServicio.objects.filter(sede_id=order.sede_id).first()
        travel = 0 if pickup else (config.minutos_reparto if config else 15)
        preparation = max((line.producto.tiempo_preparacion or 0 for line in order.detalles.all()), default=0)
        # La referencia es una fecha de evento; consultar de nuevo no reinicia el contador.
        anchor = next((h.fecha_hora for h in reversed(history) if h.estado_nuevo == order.estado_pedido), order.fecha_hora_pedido)
        if order.estado_pedido == Pedido.Estado.EN_CAMINO:
            preparation = 0
        if preparation or travel or (pickup and order.estado_pedido == Pedido.Estado.EN_CAMINO):
            eta = anchor + timedelta(minutes=preparation + travel)
        source = 'orientativa'
    if order.estado_pedido in TERMINAL:
        eta, source = None, None
    payload = {'pedido': PedidoDetalleSerializer(order).data, 'etapas': stages,
               'eta': eta, 'origen_eta': source if eta else None,
               'finalizado': order.estado_pedido in TERMINAL}
    # Incluye ETA e historial para reconocer correcciones, incluso sin cambio de estado.
    payload['revision'] = hashlib.sha256(json.dumps(payload, cls=DjangoJSONEncoder, sort_keys=True).encode()).hexdigest()[:24]
    payload['hora_servidor'] = timezone.now()
    return payload


class TrackingView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        response = Response(snapshot(customer_order(request.user, pk)))
        response['Cache-Control'] = 'no-store'
        return response


def stream_events(user, pk):
    deadline, revision, heartbeat = time.monotonic() + STREAM_SECONDS, None, 0
    logger.info('Seguimiento conectado pedido=%s', pk)
    try:
        while time.monotonic() < deadline:
            if not connection.in_atomic_block:
                close_old_connections()
            # Revalidar cuenta y propiedad, también durante la conexión.
            if not type(user).objects.filter(pk=user.pk, is_active=True).exists():
                return
            order = with_details(order_queryset()).filter(pk=pk, cliente__credencial__usuario=user).first()
            if order is None:
                return
            data = snapshot(order)
            if revision != data['revision'] or time.monotonic() >= heartbeat:
                yield f"id: {data['revision']}\nevent: snapshot\ndata: {json.dumps(data, cls=DjangoJSONEncoder)}\n\n"
                revision, heartbeat = data['revision'], time.monotonic() + 5
            if data['finalizado']:
                return
            time.sleep(STREAM_INTERVAL)
    finally:
        if not connection.in_atomic_block:
            close_old_connections()
        logger.info('Seguimiento desconectado pedido=%s', pk)


class TrackingEventsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        customer_order(request.user, pk)  # Fallos de autorización antes de abrir la respuesta.
        response = StreamingHttpResponse(stream_events(request.user, pk), content_type='text/event-stream')
        response['Cache-Control'] = 'no-cache, no-store'
        response['X-Accel-Buffering'] = 'no'
        return response
