from drf_spectacular.utils import extend_schema
from django.db.models import Prefetch
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from orders.models import DetallePedido, Pedido, Sede
from orders.permissions import IsOrderManager, branch_of, role_of

from .serializers import (
    PedidoDetalleSerializer,
    PedidoOperadorEntradaSerializer,
    PedidoPersonalSerializer,
)


def pedidos_con_detalles():
    return Pedido.objects.select_related(
        "cliente",
        "sede",
        "registro_entrada",
    ).prefetch_related(
        Prefetch("detalles", queryset=DetallePedido.objects.select_related("producto").order_by("pk"))
    )


class DetallePedidoClienteView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PedidoDetalleSerializer

    def get_queryset(self):
        return pedidos_con_detalles().filter(cliente__credencial__usuario=self.request.user)


class EsOperador(permissions.BasePermission):
    def has_permission(self, request, view):
        return role_of(request.user) == "operator"


class PedidoOperadorView(generics.GenericAPIView):
    serializer_class = PedidoOperadorEntradaSerializer

    def get_permissions(self):
        permission = (
            IsOrderManager
            if self.request.method in {"GET", "HEAD", "OPTIONS"}
            else EsOperador
        )
        return [permission()]

    @extend_schema(tags=["Pedidos"], responses={200: PedidoPersonalSerializer(many=True)})
    def get(self, request):
        if role_of(request.user) == "operator":
            sede_id = branch_of(request.user)
            if sede_id is None:
                return Response(
                    {"detail": "El operador no tiene una sede asignada."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            pedidos = pedidos_con_detalles().filter(sede_id=sede_id)
        else:
            sede_param = request.query_params.get("sede")
            pedidos = pedidos_con_detalles()
            if sede_param:
                try:
                    sede_id = int(sede_param)
                except (TypeError, ValueError):
                    raise ValidationError({"sede": "Selecciona una sede válida."})
                if sede_id < 1 or not Sede.objects.filter(pk=sede_id).exists():
                    raise ValidationError({"sede": "Selecciona una sede válida."})
                pedidos = pedidos.filter(sede_id=sede_id)

        if request.query_params.get("todos") != "true":
            pedidos = pedidos.filter(
                estado_pedido__in=[
                    Pedido.Estado.PENDIENTE,
                    Pedido.Estado.PREPARANDO,
                    Pedido.Estado.EN_CAMINO,
                ]
            )
        pedidos = pedidos.order_by("-fecha_hora_pedido", "-id_pedido")
        return Response(PedidoPersonalSerializer(pedidos, many=True).data)

    @extend_schema(tags=["Pedidos"], responses={201: PedidoPersonalSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pedido = serializer.save()
        return Response(PedidoPersonalSerializer(pedido).data, status=status.HTTP_201_CREATED)
