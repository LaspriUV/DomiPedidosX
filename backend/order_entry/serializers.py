from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from orders.models import Cliente
from orders.permissions import branch_of
from orders.serializers import DetallePedidoSerializer, PedidoCreateSerializer, PedidoSerializer

from .models import RegistroPedido


class LineaPedidoDetalleSerializer(DetallePedidoSerializer):
    nombre_producto = serializers.CharField(source="producto.nombre_producto", read_only=True)

    class Meta(DetallePedidoSerializer.Meta):
        fields = [*DetallePedidoSerializer.Meta.fields, "nombre_producto"]


class PedidoDetalleSerializer(PedidoSerializer):
    detalles = LineaPedidoDetalleSerializer(many=True, read_only=True)
    operador_creador = serializers.IntegerField(source="registro_entrada.operador_creador_id", read_only=True, default=None)
    modalidad = serializers.CharField(source="registro_entrada.modalidad", read_only=True, default=None)
    metodo_pago = serializers.CharField(source="registro_entrada.metodo_pago", read_only=True, default=None)

    class Meta(PedidoSerializer.Meta):
        fields = [*PedidoSerializer.Meta.fields, "operador_creador", "modalidad", "metodo_pago"]


class PedidoClienteEntradaSerializer(PedidoCreateSerializer):
    metodo_pago = serializers.ChoiceField(choices=RegistroPedido.MetodoPago.choices, required=False)

    @transaction.atomic
    def create(self, validated_data):
        pedido = super().create(validated_data)
        if "metodo_pago" in validated_data:
            RegistroPedido.objects.create(
                pedido=pedido,
                operador_creador=validated_data.get("operador_creador"),
                modalidad=validated_data.get("modalidad", RegistroPedido.Modalidad.DOMICILIO),
                metodo_pago=validated_data["metodo_pago"],
            )
        return pedido


class PedidoOperadorEntradaSerializer(PedidoClienteEntradaSerializer):
    cliente = serializers.PrimaryKeyRelatedField(queryset=Cliente.objects.all())
    operador_creador = serializers.HiddenField(default=serializers.CurrentUserDefault())
    modalidad = serializers.ChoiceField(choices=RegistroPedido.Modalidad.choices)
    metodo_pago = serializers.ChoiceField(choices=RegistroPedido.MetodoPago.choices)
    direccion_entrega = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def cliente_del_pedido(self, validated_data):
        return validated_data["cliente"]

    def validate_sede(self, sede):
        if sede.pk != branch_of(self.context["request"].user):
            raise PermissionDenied("Solo puedes registrar pedidos en tu sede asignada.")
        return sede

    def validate(self, attrs):
        if attrs["modalidad"] == RegistroPedido.Modalidad.MOSTRADOR:
            attrs["direccion_entrega"] = ""
        elif not attrs.get("direccion_entrega"):
            raise serializers.ValidationError({"direccion_entrega": "Indica la dirección para el domicilio."})
        return attrs
