import math

from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from order_entry.models import RegistroPedido
from order_entry.serializers import PedidoPersonalSerializer

from .models import DetallePedido, Notificacion, Pedido, Repartidor
from .notifications import extraer_detalle_despacho, notificar_asignacion_repartidor
from .permissions import IsCourier, IsOrderManager, branch_of, role_of

ESTADOS_ACTIVOS = {
    Pedido.Estado.PENDIENTE,
    Pedido.Estado.PREPARANDO,
    Pedido.Estado.EN_CAMINO,
}

ESTADOS_NO_ASIGNABLES = {
    Pedido.Estado.ENTREGADO,
    Pedido.Estado.CANCELADO,
}


class AssignDeliveryInputSerializer(serializers.Serializer):
    modo = serializers.ChoiceField(
        choices=[("automatico", "Automático"), ("manual", "Manual")],
        default="automatico",
    )
    repartidor_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        if attrs["modo"] == "manual" and not attrs.get("repartidor_id"):
            raise serializers.ValidationError(
                {"repartidor_id": "Debes indicar el repartidor para asignación manual."}
            )
        return attrs


class NotificacionSerializer(serializers.ModelSerializer):
    pedido_id = serializers.IntegerField(source="pedido.id_pedido", read_only=True)
    detalle_pedido = serializers.SerializerMethodField()

    class Meta:
        model = Notificacion
        fields = [
            "id",
            "pedido_id",
            "tipo",
            "titulo",
            "mensaje",
            "detalle_pedido",
            "leida",
            "creada_en",
        ]

    def get_detalle_pedido(self, obj):
        if not obj.pedido_id:
            return None
        return extraer_detalle_despacho(obj.pedido)


class CourierPedidoSerializer(PedidoPersonalSerializer):
    asignado_a_mi = serializers.SerializerMethodField()
    numero_pedido = serializers.IntegerField(source="id_pedido", read_only=True)
    barrio = serializers.SerializerMethodField()

    class Meta(PedidoPersonalSerializer.Meta):
        fields = [*PedidoPersonalSerializer.Meta.fields, "numero_pedido", "barrio", "asignado_a_mi"]

    def get_barrio(self, pedido) -> str:
        return extraer_detalle_despacho(pedido)["barrio"]

    def get_asignado_a_mi(self, pedido) -> bool:
        repartidor = self.context["repartidor"]
        return pedido.repartidor_id == repartidor.id_repartidor


def _distancia_km(lat1, lon1, lat2, lon2):
    """Calcula la distancia en km (Haversine). Devuelve infinito si faltan coordenadas."""
    if None in (lat1, lon1, lat2, lon2):
        return float("inf")
    r = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lon2) - float(lon1))
    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _metricas_repartidor(repartidor, pedido, ahora):
    activos = list(
        Pedido.objects.filter(
            repartidor=repartidor,
            estado_pedido__in=ESTADOS_ACTIVOS,
        ).only("fecha_hora_pedido")
    )
    numero_pedidos = len(activos)
    tiempo_acumulado_min = sum(
        max((ahora - p.fecha_hora_pedido).total_seconds() / 60.0, 0.0)
        for p in activos
    )
    distancia = _distancia_km(
        repartidor.latitud,
        repartidor.longitud,
        pedido.cliente.latitud,
        pedido.cliente.longitud,
    )
    return {
        "numero_pedidos": numero_pedidos,
        "tiempo_acumulado_min": round(tiempo_acumulado_min, 2),
        "distancia_km": None if math.isinf(distancia) else round(distancia, 2),
        "_clave_orden": (
            numero_pedidos,
            round(tiempo_acumulado_min, 2),
            distancia,
            repartidor.id_repartidor,
        ),
    }


class AssignDeliveryView(APIView):
    """Asigna un repartidor (manual o automático) a un pedido y genera notificación web (HU-D7)."""

    permission_classes = [permissions.IsAuthenticated, IsOrderManager]

    @transaction.atomic
    def post(self, request, pk):
        serializer = AssignDeliveryInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        modo = serializer.validated_data["modo"]
        repartidor_id = serializer.validated_data.get("repartidor_id")

        try:
            pedido = (
                Pedido.objects.select_for_update(of=("self",))
                .select_related("cliente", "sede")
                .get(pk=pk)
            )
        except Pedido.DoesNotExist:
            return Response(
                {"detail": "Pedido no encontrado."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if role_of(request.user) == "operator":
            sede_usuario = branch_of(request.user)
            if sede_usuario is None or pedido.sede_id != sede_usuario:
                return Response(
                    {"detail": "Solo puedes asignar pedidos de tu sede."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        if pedido.estado_pedido in ESTADOS_NO_ASIGNABLES:
            return Response(
                {"detail": f"No se puede asignar un pedido en estado '{pedido.estado_pedido}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if pedido.repartidor_id is not None:
            return Response(
                {"detail": "El pedido ya tiene un repartidor asignado."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        registro = getattr(pedido, "registro_entrada", None)
        if registro and registro.modalidad == "mostrador":
            return Response(
                {"detail": "Un pedido en modalidad mostrador no requiere repartidor."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ahora = timezone.now()
        disponibles = list(
            Repartidor.objects.select_for_update().filter(
                sede_id=pedido.sede_id,
                estado_operativo__iexact=Repartidor.EstadoOperativo.DISPONIBLE,
            )
        )

        if modo == "manual":
            repartidor = next(
                (r for r in disponibles if r.id_repartidor == repartidor_id),
                None,
            )
            if repartidor is None:
                return Response(
                    {"detail": "El repartidor no existe, no pertenece a la sede o no está disponible."},
                    status=status.HTTP_409_CONFLICT,
                )
            metricas = _metricas_repartidor(repartidor, pedido, ahora)
        else:
            if not disponibles:
                return Response(
                    {"detail": "No hay repartidores disponibles en esta sede."},
                    status=status.HTTP_409_CONFLICT,
                )
            evaluados = [
                (r, _metricas_repartidor(r, pedido, ahora)) for r in disponibles
            ]
            repartidor, metricas = min(evaluados, key=lambda item: item[1]["_clave_orden"])

        pedido.repartidor = repartidor
        pedido.save(update_fields=["repartidor"])

        notificacion = notificar_asignacion_repartidor(pedido, repartidor)

        return Response(
            {
                "id_pedido": pedido.id_pedido,
                "modo": modo,
                "repartidor": {
                    "id_repartidor": repartidor.id_repartidor,
                    "nombre": f"{repartidor.nombre_repartidor} {repartidor.apellido_repartidor}".strip(),
                    "telefono": repartidor.telefono_repartidor,
                    "placa_vehiculo": repartidor.placa_vehiculo,
                },
                "criterios": {
                    "numero_pedidos": metricas["numero_pedidos"],
                    "tiempo_acumulado_min": metricas["tiempo_acumulado_min"],
                    "distancia_km": metricas["distancia_km"],
                },
                "notificacion_id": notificacion.id if notificacion else None,
            },
            status=status.HTTP_200_OK,
        )


class NotificationListView(APIView):
    """Lista las notificaciones web del usuario autenticado (ej. repartidor)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = (
            Notificacion.objects.filter(usuario=request.user)
            .select_related("pedido__cliente", "pedido__sede", "pedido__registro_entrada")
        )
        if request.query_params.get("solo_no_leidas") == "true":
            qs = qs.filter(leida=False)
        return Response(NotificacionSerializer(qs, many=True).data)


class NotificationReadView(APIView):
    """Marca una notificación web como leída."""

    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        try:
            notificacion = Notificacion.objects.get(pk=pk, usuario=request.user)
        except Notificacion.DoesNotExist:
            return Response(
                {"detail": "Notificación no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            )
        notificacion.leida = True
        notificacion.save(update_fields=["leida"])
        return Response(NotificacionSerializer(notificacion).data)


class CourierOrdersView(APIView):
    permission_classes = [IsCourier]

    def get(self, request):
        sede_id = branch_of(request.user)
        if sede_id is None:
            return Response(
                {"detail": "El repartidor no tiene una sede asignada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        repartidor = Repartidor.objects.filter(
            usuario=request.user,
            sede_id=sede_id,
        ).first()
        if repartidor is None:
            return Response(
                {"detail": "Tu cuenta no tiene un perfil de repartidor en esta sede."},
                status=status.HTTP_403_FORBIDDEN,
            )

        pedidos = (
            Pedido.objects.filter(sede_id=sede_id)
            .filter(
                Q(estado_pedido=Pedido.Estado.EN_CAMINO, repartidor__isnull=True)
                | Q(repartidor=repartidor, estado_pedido__in=ESTADOS_ACTIVOS),
                Q(registro_entrada__isnull=True)
                | ~Q(registro_entrada__modalidad=RegistroPedido.Modalidad.MOSTRADOR),
            )
            .select_related("cliente", "sede", "registro_entrada")
            .prefetch_related(
                Prefetch(
                    "detalles",
                    queryset=DetallePedido.objects.select_related("producto").order_by("pk"),
                )
            )
            .order_by("fecha_hora_pedido", "id_pedido")
        )
        serializer = CourierPedidoSerializer(
            pedidos,
            many=True,
            context={"repartidor": repartidor},
        )
        return Response(serializer.data)


class AcceptCourierOrderView(APIView):
    permission_classes = [IsCourier]

    @transaction.atomic
    def post(self, request, pk):
        sede_id = branch_of(request.user)
        if sede_id is None:
            return Response(
                {"detail": "El repartidor no tiene una sede asignada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        repartidor = Repartidor.objects.filter(
            usuario=request.user,
            sede_id=sede_id,
        ).first()
        if repartidor is None:
            return Response(
                {"detail": "Tu cuenta no tiene un perfil de repartidor en esta sede."},
                status=status.HTTP_403_FORBIDDEN,
            )

        pedido = (
            Pedido.objects.select_for_update()
            .filter(pk=pk, sede_id=sede_id)
            .first()
        )
        if pedido is None:
            return Response(
                {"detail": "Pedido no encontrado en tu sede."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if pedido.estado_pedido != Pedido.Estado.EN_CAMINO:
            return Response(
                {"detail": "Solo puedes aceptar pedidos en estado En Camino."},
                status=status.HTTP_409_CONFLICT,
            )
        registro = getattr(pedido, "registro_entrada", None)
        if registro and registro.modalidad == RegistroPedido.Modalidad.MOSTRADOR:
            return Response(
                {"detail": "Los pedidos para recoger en sede no requieren repartidor."},
                status=status.HTTP_409_CONFLICT,
            )
        if pedido.repartidor_id is not None:
            if pedido.repartidor_id == repartidor.id_repartidor:
                return Response(
                    {
                        "id_pedido": pedido.id_pedido,
                        "estado_pedido": pedido.estado_pedido,
                        "asignado_a_mi": True,
                    }
                )
            return Response(
                {"detail": "Este pedido ya fue aceptado por otro repartidor."},
                status=status.HTTP_409_CONFLICT,
            )

        pedido.repartidor = repartidor
        pedido.save(update_fields=["repartidor"])
        return Response(
            {
                "id_pedido": pedido.id_pedido,
                "estado_pedido": pedido.estado_pedido,
                "asignado_a_mi": True,
            },
            status=status.HTTP_200_OK,
        )