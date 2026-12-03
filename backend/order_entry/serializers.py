from datetime import date

from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from orders.models import Cliente, Pedido
from orders.permissions import branch_of
from orders.serializers import DetallePedidoSerializer, PedidoCreateSerializer, PedidoSerializer

from .models import CLIENTE_FINAL_CORREO, RegistroPedido


class CalificacionRepartidorSerializer(serializers.Serializer):
    calificacion_repartidor = serializers.IntegerField(min_value=1, max_value=5)
    observacion_repartidor = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )


class LineaPedidoDetalleSerializer(DetallePedidoSerializer):
    nombre_producto = serializers.CharField(source="producto.nombre_producto", read_only=True)

    class Meta(DetallePedidoSerializer.Meta):
        fields = [*DetallePedidoSerializer.Meta.fields, "nombre_producto"]


class PedidoDetalleSerializer(PedidoSerializer):
    detalles = LineaPedidoDetalleSerializer(many=True, read_only=True)
    calificacion_repartidor = serializers.IntegerField(read_only=True, allow_null=True)
    observacion_repartidor = serializers.CharField(read_only=True)
    puede_calificar_repartidor = serializers.SerializerMethodField()
    latitud_entrega = serializers.DecimalField(source="ubicacion_entrega.latitud", max_digits=9, decimal_places=6, read_only=True, default=None)
    longitud_entrega = serializers.DecimalField(source="ubicacion_entrega.longitud", max_digits=9, decimal_places=6, read_only=True, default=None)
    operador_creador = serializers.IntegerField(source="registro_entrada.operador_creador_id", read_only=True, default=None)
    modalidad = serializers.CharField(source="registro_entrada.modalidad", read_only=True, default=None)
    metodo_pago = serializers.CharField(source="registro_entrada.metodo_pago", read_only=True, default=None)
    cliente_final = serializers.BooleanField(
        source="registro_entrada.cliente_final",
        read_only=True,
        default=False,
    )

    class Meta(PedidoSerializer.Meta):
        fields = [
            *PedidoSerializer.Meta.fields,
            "calificacion_repartidor",
            "observacion_repartidor",
            "puede_calificar_repartidor",
            "operador_creador",
            "modalidad",
            "metodo_pago",
            "cliente_final",
            "latitud_entrega",
            "longitud_entrega",
        ]

    def get_puede_calificar_repartidor(self, pedido):
        return (
            pedido.estado_pedido == Pedido.Estado.ENTREGADO
            and pedido.repartidor_id is not None
            and pedido.calificacion_repartidor is None
        )


class PedidoPersonalSerializer(PedidoDetalleSerializer):
    cliente_nombre = serializers.SerializerMethodField()
    telefono_cliente = serializers.SerializerMethodField()
    sede_nombre = serializers.CharField(source="sede.nombre_sede", read_only=True)

    class Meta(PedidoDetalleSerializer.Meta):
        fields = [
            *PedidoDetalleSerializer.Meta.fields,
            "cliente_nombre",
            "telefono_cliente",
            "sede_nombre",
        ]

    def get_cliente_nombre(self, pedido):
        registro = getattr(pedido, "registro_entrada", None)
        return (
            (registro.contacto_nombre if registro else "")
            or pedido.cliente.nombre_completo
        )

    def get_telefono_cliente(self, pedido):
        registro = getattr(pedido, "registro_entrada", None)
        return (
            (registro.contacto_telefono if registro else "")
            or pedido.cliente.telefono_cliente
        )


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
                cliente_final=validated_data.get("cliente_final", False),
                contacto_nombre=validated_data.get("contacto_nombre", ""),
                contacto_telefono=validated_data.get("contacto_telefono", ""),
            )
        return pedido


class PedidoOperadorEntradaSerializer(PedidoClienteEntradaSerializer):
    cliente = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.exclude(correo_cliente=CLIENTE_FINAL_CORREO),
        required=False,
    )
    cliente_final = serializers.BooleanField(required=False, default=False)
    contacto_nombre = serializers.CharField(max_length=100, required=False, allow_blank=True)
    contacto_telefono = serializers.CharField(max_length=20, required=False, allow_blank=True)
    operador_creador = serializers.HiddenField(default=serializers.CurrentUserDefault())
    modalidad = serializers.ChoiceField(choices=RegistroPedido.Modalidad.choices)
    metodo_pago = serializers.ChoiceField(choices=RegistroPedido.MetodoPago.choices)
    direccion_entrega = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def cliente_del_pedido(self, validated_data):
        if validated_data.get("cliente_final"):
            cliente, _ = Cliente.objects.get_or_create(
                correo_cliente=CLIENTE_FINAL_CORREO,
                defaults={
                    "tipo_documento": "NIT",
                    "numero_documento": "CLIENTE-FINAL",
                    "nombres": "CLIENTE-FINAL",
                    "apellidos": "",
                    "telefono_cliente": "",
                    "direccion_residencia": "",
                    "fecha_nacimiento": date(2000, 1, 1),
                },
            )
            return cliente
        return validated_data["cliente"]

    def validate_sede(self, sede):
        if sede.pk != branch_of(self.context["request"].user):
            raise PermissionDenied("Solo puedes registrar pedidos en tu sede asignada.")
        return super().validate_sede(sede)

    def validate(self, attrs):
        if attrs["cliente_final"]:
            if attrs.get("cliente") is not None:
                raise serializers.ValidationError(
                    {"cliente": "No selecciones un cliente registrado junto a CLIENTE-FINAL."}
                )
            errores = {}
            for campo in ("contacto_nombre", "contacto_telefono"):
                valor = attrs.get(campo, "").strip()
                if not valor:
                    errores[campo] = "Este dato es obligatorio para CLIENTE-FINAL."
                else:
                    attrs[campo] = valor
            if errores:
                raise serializers.ValidationError(errores)
        elif "cliente" not in attrs:
            raise serializers.ValidationError(
                {"cliente": "Selecciona un cliente o usa CLIENTE-FINAL."}
            )
        else:
            attrs.pop("contacto_nombre", None)
            attrs.pop("contacto_telefono", None)

        if attrs["modalidad"] == RegistroPedido.Modalidad.MOSTRADOR:
            attrs["direccion_entrega"] = ""
        elif not attrs.get("direccion_entrega"):
            raise serializers.ValidationError({"direccion_entrega": "Indica la dirección para el domicilio."})
        return super().validate(attrs)
