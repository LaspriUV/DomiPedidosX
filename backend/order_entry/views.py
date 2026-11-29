from drf_spectacular.utils import extend_schema
from django.db.models import Prefetch
from rest_framework import generics, permissions, status
from rest_framework.response import Response

from orders.models import DetallePedido, Pedido
from orders.permissions import role_of

from .serializers import PedidoDetalleSerializer, PedidoOperadorEntradaSerializer


def pedidos_con_detalles():
    return Pedido.objects.select_related("registro_entrada").prefetch_related(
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
    permission_classes = [EsOperador]
    serializer_class = PedidoOperadorEntradaSerializer

    @extend_schema(tags=["Pedidos"], responses={201: PedidoDetalleSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pedido = serializer.save()
        return Response(PedidoDetalleSerializer(pedido).data, status=status.HTTP_201_CREATED)
