from datetime import date
from decimal import Decimal
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from service_rules.serializers import UbicacionSerializer

from .models import (
    AuditoriaPersonal,
    Carrito,
    Cliente,
    CredencialCliente,
    DetallePedido,
    HistorialEstadoPedido,
    Inventario,
    ItemCarrito,
    Pedido,
    PerfilTrabajador,
    Producto,
    Sede,
)
from .permissions import branch_of, role_of

from .coverage_service import (
            validar_cobertura_direccion,
            validar_pedido_minimo_zona,
        )

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    # Datos del usuario Django
    email = serializers.EmailField(max_length=100)
    password = serializers.CharField(write_only=True, min_length=8)

    # Datos del cliente
    nombres = serializers.CharField(max_length=50)
    apellidos = serializers.CharField(max_length=50)
    tipo_documento = serializers.ChoiceField(
        choices=[("CC", "CC"), ("CE", "CE"), ("NIT", "NIT"), ("TI", "TI")]
    )
    numero_documento = serializers.CharField(max_length=20)
    telefono_cliente = serializers.CharField(
        max_length=15, required=False, allow_blank=True
    )
    extension_telefonica = serializers.CharField(
        max_length=10, required=False, allow_blank=True
    )
    direccion_residencia = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    referencia_direccion = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    latitud = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-90,
        max_value=90,
        required=False,
        allow_null=True,
    )
    longitud = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-180,
        max_value=180,
        required=False,
        allow_null=True,
    )
    fecha_nacimiento = serializers.DateField()

    def validate_nombres(self, value):
        value = value.strip()
        if not re.fullmatch(r"[^\d\W]+(?: [^\d\W]+)*", value, re.UNICODE):
            raise serializers.ValidationError("Los nombres solo pueden contener letras.")
        return value

    def validate_apellidos(self, value):
        value = value.strip()
        if not re.fullmatch(r"[^\d\W]+(?: [^\d\W]+)*", value, re.UNICODE):
            raise serializers.ValidationError("Los apellidos solo pueden contener letras.")
        return value

    def validate_fecha_nacimiento(self, value):
        today = timezone.localdate()
        if value < date(1930, 1, 1):
            raise serializers.ValidationError(
                "La fecha de nacimiento debe ser desde 1930."
            )
        if value > today:
            raise serializers.ValidationError(
                "La fecha de nacimiento no puede ser futura."
            )
        return value

    def validate_email(self, value):
        value = value.strip().lower()

        correo_en_uso = (
            User.objects.filter(username__iexact=value).exists()
            or User.objects.filter(email__iexact=value).exists()
            or Cliente.objects.filter(correo_cliente__iexact=value).exists()
        )

        if correo_en_uso:
            raise serializers.ValidationError("Ya existe una cuenta con este correo.")

        return value

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)
        return value

    def validate(self, attrs):
        tiene_latitud = attrs.get("latitud") is not None
        tiene_longitud = attrs.get("longitud") is not None

        if tiene_latitud != tiene_longitud:
            raise serializers.ValidationError(
                {"latitud": "Envía latitud y longitud juntas."}
            )

        numero = attrs["numero_documento"].strip()
        if Cliente.objects.filter(
            tipo_documento=attrs["tipo_documento"],
            numero_documento=numero,
        ).exists():
            raise serializers.ValidationError(
                {"numero_documento": "Este documento ya está registrado."}
            )
        attrs["numero_documento"] = numero

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data["email"]
        password = validated_data["password"]

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=validated_data["nombres"],
            last_name=validated_data["apellidos"],
        )

        cliente = Cliente.objects.create(
            nombres=validated_data["nombres"],
            apellidos=validated_data["apellidos"],
            tipo_documento=validated_data["tipo_documento"],
            numero_documento=validated_data["numero_documento"],
            telefono_cliente=validated_data.get("telefono_cliente", ""),
            extension_telefonica=validated_data.get("extension_telefonica", ""),
            correo_cliente=email,
            direccion_residencia=validated_data.get("direccion_residencia", ""),
            referencia_direccion=validated_data.get("referencia_direccion", ""),
            latitud=validated_data.get("latitud"),
            longitud=validated_data.get("longitud"),
            fecha_nacimiento=validated_data["fecha_nacimiento"],
        )

        CredencialCliente.objects.create(
            cliente=cliente,
            usuario=user,
        )

        return user


class SedeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sede
        fields = [
            "id_sede",
            "nombre_sede",
            "barrio_sede",
            "direccion",
            "activa",
            "dias_atencion",
            "horario_atencion_apertura",
            "horario_atencion_cierre",
        ]


class SedeHorarioSerializer(serializers.ModelSerializer):
    esta_abierta = serializers.SerializerMethodField()
    dias_atencion = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6),
        allow_empty=False,
    )

    class Meta:
        model = Sede
        fields = [
            "id_sede",
            "nombre_sede",
            "activa",
            "dias_atencion",
            "horario_atencion_apertura",
            "horario_atencion_cierre",
            "esta_abierta",
        ]
        read_only_fields = ["id_sede", "nombre_sede", "esta_abierta"]

    def get_esta_abierta(self, obj) -> bool:
        return obj.esta_en_horario()

    def validate_dias_atencion(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError(
                "No repitas un día de la semana."
            )
        return sorted(value)

    def validate(self, data):
        apertura = data.get(
            "horario_atencion_apertura",
            getattr(self.instance, "horario_atencion_apertura", None),
        )
        cierre = data.get(
            "horario_atencion_cierre",
            getattr(self.instance, "horario_atencion_cierre", None),
        )
        if apertura and cierre and apertura == cierre:
            raise serializers.ValidationError(
                {
                    "horario_atencion_cierre": (
                        "La hora de apertura y cierre deben ser diferentes."
                    )
                }
            )
        return data


class DetallePedidoSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetallePedido
        fields = [
            "id_linea",
            "producto",
            "cantidad",
            "precio_unitario_aplicado",
            "subtotal_linea",
            "iva_aplicado",
        ]


class PedidoSerializer(serializers.ModelSerializer):
    detalles = DetallePedidoSerializer(many=True, read_only=True)
    promocion_aplicada = serializers.SerializerMethodField()
    resumen_pago = serializers.SerializerMethodField()

    class Meta:
        model = Pedido
        fields = [
            "id_pedido",
            "cliente",
            "sede",
            "estado_pedido",
            "direccion_entrega",
            "notas_cliente",
            "tarifa_domicilio",
            "fecha_hora_pedido",
            "tiempo_estimado_entrega",
            "detalles",
            "promocion_aplicada",
            "resumen_pago",
        ]
        read_only_fields = fields

    def get_promocion_aplicada(self, obj):
        uso = getattr(obj, "uso_promocion", None)
        if uso is None:
            return None
        return {
            "codigo": uso.promocion.codigo,
            "nombre": uso.promocion.nombre,
            "tipo_estrategia": uso.promocion.tipo_estrategia,
            "descuento_aplicado": f"{uso.descuento_aplicado:.2f}",
        }

    def get_resumen_pago(self, obj):
        subtotal = sum(
            (
                d.subtotal_linea
                if d.subtotal_linea is not None
                else (d.precio_unitario_aplicado * d.cantidad)
                for d in obj.detalles.all()
            ),
            Decimal("0.00"),
        )
        uso = getattr(obj, "uso_promocion", None)
        descuento = uso.descuento_aplicado if uso is not None else Decimal("0.00")
        domicilio = obj.tarifa_domicilio or Decimal("0.00")
        total = max(Decimal("0.00"), subtotal - descuento) + domicilio
        return {
            "subtotal": f"{subtotal:.2f}",
            "descuento": f"{descuento:.2f}",
            "tarifa_domicilio": f"{domicilio:.2f}",
            "total": f"{total:.2f}",
        }

# Serializadores para la cola de pedidos de cocina
class PedidoCocinaItemSerializer(serializers.ModelSerializer):
    producto_id = serializers.IntegerField(read_only=True)
    nombre_producto = serializers.CharField(
        source="producto.nombre_producto",
        read_only=True,
    )

    class Meta:
        model = DetallePedido
        fields = ["id_linea", "producto_id", "nombre_producto", "cantidad"]
        read_only_fields = fields


class PedidoCocinaSerializer(serializers.ModelSerializer):
    sede_id = serializers.IntegerField(read_only=True)
    sede_nombre = serializers.CharField(source="sede.nombre_sede", read_only=True)
    modalidad = serializers.CharField(
        source="registro_entrada.modalidad",
        read_only=True,
        default=None,
    )
    detalles = PedidoCocinaItemSerializer(many=True, read_only=True)

    class Meta:
        model = Pedido
        fields = [
            "id_pedido",
            "sede_id",
            "sede_nombre",
            "modalidad",
            "estado_pedido",
            "fecha_hora_pedido",
            "notas_cliente",
            "detalles",
        ]
        read_only_fields = fields


class PedidosCocinaColumnasSerializer(serializers.Serializer):
    recibidos = PedidoCocinaSerializer(many=True)
    en_preparacion = PedidoCocinaSerializer(many=True)
    en_camino = PedidoCocinaSerializer(many=True)


class PedidosCocinaRespuestaSerializer(serializers.Serializer):
    pedidos_por_estado = PedidosCocinaColumnasSerializer()


class LineaPedidoEntradaSerializer(serializers.Serializer):
    producto_id = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=1, max_value=20)


class PedidoCreateSerializer(UbicacionSerializer):
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all())
    direccion_entrega = serializers.CharField(max_length=150)
    notas_cliente = serializers.CharField(
        max_length=500, required=False, allow_blank=True
    )
    codigo_promocion = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default=""
    )
    items = LineaPedidoEntradaSerializer(many=True, allow_empty=False)

    def cliente_del_pedido(self, validated_data):
        try:
            return Cliente.objects.get(credencial__usuario=self.context["request"].user)
        except Cliente.DoesNotExist:
            raise serializers.ValidationError(
                {"detail": "Esta cuenta no tiene perfil de cliente."}
            )

    def validate_sede(self, sede):
        if not sede.esta_en_horario():
            raise serializers.ValidationError(
                "La sede está fuera de su horario de atención y no acepta pedidos."
            )
        return sede

    @transaction.atomic
    def create(self, validated_data):
        from .capacity_service import validar_capacidad_o_bloquear
        from .catalog_views import in_branch, public_products
        from .coverage_service import validar_cobertura_direccion
        from .promotions_service import (
            registrar_uso_promocion,
            validar_promocion_para_pedido,
        )
        from service_rules.availability import validar_disponibilidad

        sede = Sede.objects.select_for_update().get(pk=validated_data["sede"].pk)
        if not sede.esta_en_horario():
            raise serializers.ValidationError(
                {"sede": "La sede está fuera de su horario de atención y no acepta pedidos."}
            )
        # HU-E3: Bloquea nuevos pedidos si la sede alcanzó el tope de capacidad y sugiere alternativas.
        validar_capacidad_o_bloquear(sede)

        validated_data["sede"] = sede
        from service_rules.availability import validar_disponibilidad
        validar_disponibilidad(sede, validated_data)
        items_data = validated_data.pop("items")
        codigo_promocion = (validated_data.pop("codigo_promocion", "") or "").strip()
        cliente = self.cliente_del_pedido(validated_data)

        # HU-E6: Validar que la dirección georreferenciada esté dentro de la zona de cobertura.
        modalidad = (
            validated_data.get("modalidad")
            or (
                self.initial_data.get("modalidad")
                if isinstance(self.initial_data, dict)
                else None
            )
            or ""
        ).lower()
        es_mostrador = modalidad == "mostrador"

        if es_mostrador:
            latitud_entrega = None
            longitud_entrega = None
            cobertura = {
                "zona": None,
                "tarifa_domicilio": Decimal("0.00"),
                "tiempo_estimado_minutos": None,
            }
        else:
            latitud_entrega = validated_data.get("latitud_entrega")
            longitud_entrega = validated_data.get("longitud_entrega")

            if latitud_entrega is None and getattr(cliente, "latitud", None) is not None:
                latitud_entrega = cliente.latitud
            if longitud_entrega is None and getattr(cliente, "longitud", None) is not None:
                longitud_entrega = cliente.longitud

            cobertura = validar_cobertura_direccion(
                sede=sede,
                latitud=latitud_entrega,
                longitud=longitud_entrega,
            )
            if not cobertura["en_cobertura"]:
                raise serializers.ValidationError(
                    {
                        "detail": cobertura["mensaje"],
                        "codigo": "FUERA_DE_COBERTURA",
                        "distancia_km": cobertura["distancia_km"],
                    }
                )

        product_ids = [item["producto_id"] for item in items_data]
        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError(
                {"items": "Agrupa las cantidades de cada producto en una sola línea."}
            )
        # Bloquea las filas mientras se confirma el pedido para validar la publicación.
        available = in_branch(public_products(), validated_data["sede"].pk).filter(
            pk__in=product_ids
        )
        products = {
            p.pk: p
            for p in Producto.objects.select_for_update()
            .filter(pk__in=product_ids)
            .order_by("pk")
        }
        if len(products) != len(product_ids) or available.count() != len(product_ids):
            raise serializers.ValidationError(
                {
                    "items": (
                        "Un producto ya no está disponible en esta sede. "
                        "Actualiza el menú."
                    )
                }
            )

        # HU-B14: Validar y descontar inventario por sede de forma atómica.
        inventarios = {
            inv.producto_id: inv
            for inv in Inventario.objects.select_for_update()
            .filter(sede=validated_data["sede"], producto_id__in=product_ids)
            .order_by("pk")
        }
        subtotal_pedido = Decimal("0.00")
        for item in items_data:
            producto = products[item["producto_id"]]
            subtotal_pedido += producto.precio_venta * item["cantidad"]
            inv = inventarios.get(producto.pk)
            if inv is not None:
                if not inv.activo or inv.cantidad_disponible <= 0:
                    raise serializers.ValidationError(
                        {
                            "items": (
                                f"El producto '{producto.nombre_producto}' "
                                "está agotado en esta sede."
                            )
                        }
                    )
                if inv.cantidad_disponible < item["cantidad"]:
                    raise serializers.ValidationError(
                        {
                            "items": (
                                f"Stock insuficiente para '{producto.nombre_producto}' "
                                f"(disponibles: {inv.cantidad_disponible})."
                            )
                        }
                    )

        # HU-B16 / HU-E10: Validar vigencia, productos de combo y cupo diario bajo bloqueo.
        promocion_aplicada = None
        descuento_promocion = Decimal("0.00")
        if codigo_promocion:
            promocion_aplicada, descuento_promocion, _ = validar_promocion_para_pedido(
                codigo=codigo_promocion,
                sede=sede,
                subtotal=subtotal_pedido,
                lock=True,
                items=items_data,
                productos_map=products,
            )

        # HU-E9: Verificar que el valor del pedido alcance el mínimo configurado de la zona.
        if not es_mostrador:
            valor_neto_pedido = max(Decimal("0.00"), subtotal_pedido - descuento_promocion)
            validar_pedido_minimo_zona(cobertura["zona"], valor_neto_pedido)

        pedido = Pedido.objects.create(
            cliente=cliente,
            sede=validated_data["sede"],
            direccion_entrega=validated_data["direccion_entrega"],
            notas_cliente=validated_data.get("notas_cliente", ""),
            latitud_entrega=latitud_entrega,
            longitud_entrega=longitud_entrega,
            zona_cobertura=cobertura["zona"],
            tarifa_domicilio=cobertura["tarifa_domicilio"] or Decimal("0.00"),
            tiempo_estimado_minutos=cobertura["tiempo_estimado_minutos"],
        )
        if validated_data.get("latitud_entrega") is not None and validated_data.get("longitud_entrega") is not None:
            from service_rules.models import UbicacionEntrega
            UbicacionEntrega.objects.create(pedido=pedido, latitud=validated_data["latitud_entrega"],
                                           longitud=validated_data["longitud_entrega"])

        if latitud_entrega is not None and longitud_entrega is not None:
            from service_rules.models import UbicacionEntrega

            UbicacionEntrega.objects.update_or_create(
                pedido=pedido,
                defaults={
                    "latitud": latitud_entrega,
                    "longitud": longitud_entrega,
                },
            )

        for item in items_data:
            producto = products[item["producto_id"]]
            subtotal_linea = (producto.precio_venta * item["cantidad"]).quantize(
                Decimal("0.01")
            )
            DetallePedido.objects.create(
                pedido=pedido,
                producto=producto,
                cantidad=item["cantidad"],
                precio_unitario_aplicado=producto.precio_venta,
                subtotal_linea=subtotal_linea,
            )
            inv = inventarios.get(producto.pk)
            if inv is not None:
                inv.cantidad_disponible -= item["cantidad"]
                inv.save(update_fields=["cantidad_disponible"])

        if promocion_aplicada is not None:
            registrar_uso_promocion(
                promocion=promocion_aplicada,
                pedido=pedido,
                cliente=cliente,
                descuento=descuento_promocion,
            )

        return pedido

class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=100)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)


class TeamMemberStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()
    motivo = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )


class AuditoriaPersonalSerializer(serializers.ModelSerializer):
    administrador_username = serializers.CharField(
        source="administrador.username", read_only=True
    )
    usuario_afectado_username = serializers.CharField(
        source="usuario_afectado.username", read_only=True
    )

    class Meta:
        model = AuditoriaPersonal
        fields = [
            "id",
            "administrador",
            "administrador_username",
            "usuario_afectado",
            "usuario_afectado_username",
            "estado_anterior",
            "estado_nuevo",
            "motivo",
            "fecha_hora",
        ]
        read_only_fields = fields


class TeamMemberSerializer(serializers.ModelSerializer):
    rol = serializers.CharField(source="perfil_trabajador.rol", default="sin_rol")
    rol_display = serializers.CharField(
        source="perfil_trabajador.get_rol_display", default="Sin rol"
    )
    sede_id = serializers.IntegerField(
        source="perfil_trabajador.sede.id_sede", default=None, allow_null=True
    )
    sede_nombre = serializers.CharField(
        source="perfil_trabajador.sede.nombre_sede", default=None, allow_null=True
    )
    telefono = serializers.CharField(source="perfil_trabajador.telefono", default="")

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "rol",
            "rol_display",
            "sede_id",
            "sede_nombre",
            "telefono",
            "is_active",
        ]


class TeamMemberCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=8)
    rol = serializers.ChoiceField(choices=PerfilTrabajador.Rol.choices)
    sede_id = serializers.IntegerField(required=False, allow_null=True)
    telefono = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Ya existe una cuenta registrada con este correo electrónico."
            )
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError(
                "Ya existe una cuenta con este nombre de usuario."
            )
        return value

    def validate_sede_id(self, value):
        if value is not None and not Sede.objects.filter(id_sede=value).exists():
            raise serializers.ValidationError("La sede especificada no existe.")
        return value

    def create(self, validated_data):
        rol = validated_data.pop("rol")
        sede_id = validated_data.pop("sede_id", None)
        telefono = validated_data.pop("telefono", "")
        password = validated_data.pop("password")
        with transaction.atomic():
            user = User.objects.create_user(
                password=password,
                is_staff=True,
                is_active=True,
                **validated_data,
            )
            PerfilTrabajador.objects.create(
                usuario=user, rol=rol, sede_id=sede_id, telefono=telefono
            )
        return user


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError(
                {"current_password": "La contraseña actual no es correcta."}
            )
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "Las contraseñas nuevas no coinciden."}
            )
        try:
            validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": error.messages})
        return attrs


class CustomerProfileUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=100)
    nombres = serializers.CharField(max_length=50)
    apellidos = serializers.CharField(max_length=50)
    tipo_documento = serializers.ChoiceField(
        choices=[("CC", "CC"), ("CE", "CE"), ("NIT", "NIT"), ("TI", "TI")]
    )
    numero_documento = serializers.CharField(max_length=20)
    telefono_cliente = serializers.CharField(
        max_length=15, required=False, allow_blank=True
    )
    extension_telefonica = serializers.CharField(
        max_length=10, required=False, allow_blank=True
    )
    direccion_residencia = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    referencia_direccion = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    latitud = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-90,
        max_value=90,
        required=False,
        allow_null=True,
    )
    longitud = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-180,
        max_value=180,
        required=False,
        allow_null=True,
    )
    fecha_nacimiento = serializers.DateField()

    def validate_nombres(self, value):
        value = value.strip()
        if not re.fullmatch(r"[^\d\W]+(?: [^\d\W]+)*", value, re.UNICODE):
            raise serializers.ValidationError("Los nombres solo pueden contener letras.")
        return value

    def validate_apellidos(self, value):
        value = value.strip()
        if not re.fullmatch(r"[^\d\W]+(?: [^\d\W]+)*", value, re.UNICODE):
            raise serializers.ValidationError("Los apellidos solo pueden contener letras.")
        return value

    def validate_fecha_nacimiento(self, value):
        today = timezone.localdate()
        if value < date(1930, 1, 1):
            raise serializers.ValidationError(
                "La fecha de nacimiento debe ser desde 1930."
            )
        if value > today:
            raise serializers.ValidationError(
                "La fecha de nacimiento no puede ser futura."
            )
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        user = self.context["request"].user
        cliente = Cliente.objects.filter(credencial__usuario=user).first()

        clientes_qs = Cliente.objects.filter(correo_cliente__iexact=value)
        if cliente is not None:
            clientes_qs = clientes_qs.exclude(pk=cliente.pk)

        correo_en_uso = (
            User.objects.exclude(pk=user.pk).filter(username__iexact=value).exists()
            or User.objects.exclude(pk=user.pk).filter(email__iexact=value).exists()
            or clientes_qs.exists()
        )
        if correo_en_uso:
            raise serializers.ValidationError("Ya existe una cuenta con este correo.")
        return value

    def validate(self, attrs):
        tiene_latitud = attrs.get("latitud") is not None
        tiene_longitud = attrs.get("longitud") is not None
        if tiene_latitud != tiene_longitud:
            raise serializers.ValidationError(
                {"latitud": "Envía latitud y longitud juntas."}
            )

        request = self.context["request"]
        cliente = Cliente.objects.filter(credencial__usuario=request.user).first()
        numero = attrs["numero_documento"].strip()
        if cliente and (
            attrs["tipo_documento"] != cliente.tipo_documento
            or numero != cliente.numero_documento
        ):
            raise serializers.ValidationError(
                {
                    "tipo_documento": (
                        "El tipo y número de documento no se pueden modificar."
                    )
                }
            )

        duplicado_qs = Cliente.objects.filter(
            tipo_documento=attrs["tipo_documento"],
            numero_documento=numero,
        )
        if cliente is not None:
            duplicado_qs = duplicado_qs.exclude(pk=cliente.pk)
        if duplicado_qs.exists():
            raise serializers.ValidationError(
                {"numero_documento": "Este documento ya está registrado."}
            )

        attrs["numero_documento"] = numero
        return attrs

    @transaction.atomic
    def update(self, cliente, validated_data):
        user = cliente.credencial.usuario
        email = validated_data["email"]

        for field in (
            "nombres",
            "apellidos",
            "telefono_cliente",
            "extension_telefonica",
            "direccion_residencia",
            "referencia_direccion",
            "latitud",
            "longitud",
            "fecha_nacimiento",
        ):
            if field in validated_data:
                setattr(cliente, field, validated_data[field])
        cliente.correo_cliente = email
        cliente.save()

        user.email = email
        user.username = email
        user.first_name = cliente.nombres
        user.last_name = cliente.apellidos
        user.save(update_fields=["email", "username", "first_name", "last_name"])
        return cliente


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["role"] = role_of(user)
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = {
            "id": self.user.id,
            "username": self.user.username,
            "email": self.user.email,
            "role": role_of(self.user),
            "sede": branch_of(self.user),
            "can_manage_menu": role_of(self.user) in {"operator", "admin"},
        }
        return data


class ItemCarritoSerializer(serializers.ModelSerializer):
    """Línea individual del carrito de compras con subtotal calculado (HU-C2)."""

    producto_id = serializers.IntegerField(source="producto.id_producto", read_only=True)
    nombre_producto = serializers.CharField(
        source="producto.nombre_producto", read_only=True
    )
    precio_unitario = serializers.DecimalField(
        source="producto.precio_venta",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    imagen_url = serializers.URLField(source="producto.imagen_url", read_only=True)
    subtotal_linea = serializers.SerializerMethodField()

    class Meta:
        model = ItemCarrito
        fields = [
            "id",
            "producto_id",
            "nombre_producto",
            "precio_unitario",
            "cantidad",
            "subtotal_linea",
            "imagen_url",
        ]

    def get_subtotal_linea(self, obj) -> str:
        return f"{obj.producto.precio_venta * obj.cantidad:.2f}"


class CarritoSerializer(serializers.ModelSerializer):
    """Carrito completo del cliente con totales recalculados automáticamente (HU-C2)."""

    items = ItemCarritoSerializer(many=True, read_only=True)
    sede_nombre = serializers.CharField(
        source="sede.nombre_sede", read_only=True, default=None
    )
    total_unidades = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    domicilio = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()

    class Meta:
        model = Carrito
        fields = [
            "id",
            "sede",
            "sede_nombre",
            "items",
            "total_unidades",
            "subtotal",
            "domicilio",
            "total",
            "actualizado_en",
        ]

    def get_total_unidades(self, obj) -> int:
        return sum(item.cantidad for item in obj.items.all())

    def _subtotal_decimal(self, obj) -> Decimal:
        return sum(
            (item.producto.precio_venta * item.cantidad for item in obj.items.all()),
            Decimal("0.00"),
        )

    def get_subtotal(self, obj) -> str:
        return f"{self._subtotal_decimal(obj):.2f}"

    def get_domicilio(self, obj) -> str:
        return "0.00"

    def get_total(self, obj) -> str:
        return f"{self._subtotal_decimal(obj):.2f}"


class CarritoAddItemSerializer(serializers.Serializer):
    """Valida la adición de un producto al carrito y su disponibilidad en sede (HU-C2, HU-B14)."""

    producto_id = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=1, max_value=20, default=1)
    sede_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)

    def validate(self, attrs):
        carrito = self.context["carrito"]
        producto_id = attrs["producto_id"]
        cantidad = attrs["cantidad"]

        try:
            producto = Producto.objects.select_related("categoria", "sede").get(
                pk=producto_id
            )
        except Producto.DoesNotExist:
            raise serializers.ValidationError({"producto_id": "El producto no existe."})

        if not producto.activo or (
            producto.categoria_id and not producto.categoria.activo
        ):
            raise serializers.ValidationError(
                {"producto_id": "Este producto no está disponible en el menú."}
            )

        sede_id = attrs.get("sede_id") or producto.sede_id or carrito.sede_id
        if not sede_id:
            raise serializers.ValidationError(
                {"sede_id": "Debes indicar la sede para agregar este producto."}
            )

        try:
            sede = Sede.objects.get(pk=sede_id)
        except Sede.DoesNotExist:
            raise serializers.ValidationError({"sede_id": "La sede indicada no existe."})

        if not sede.esta_en_horario():
            raise serializers.ValidationError(
                {"sede_id": "La sede está fuera de su horario de atención y no acepta pedidos."}
            )

        from .catalog_views import in_branch, public_products

        if not in_branch(public_products(), sede.pk).filter(pk=producto.pk).exists():
            raise serializers.ValidationError(
                {"producto_id": "Este producto no pertenece a la sede seleccionada."}
            )

        if carrito.items.exists() and carrito.sede_id and carrito.sede_id != sede.pk:
            raise serializers.ValidationError(
                {
                    "sede_id": (
                        "Tu carrito contiene productos de otra sede. "
                        "Vacíalo antes de cambiar de sede."
                    )
                }
            )

        existing = carrito.items.filter(producto=producto).first()
        nueva_cantidad = (existing.cantidad if existing else 0) + cantidad
        if nueva_cantidad > 20:
            raise serializers.ValidationError(
                {"cantidad": "No puedes agregar más de 20 unidades de un mismo producto."}
            )

        inv = Inventario.objects.filter(producto=producto, sede=sede).first()
        if inv is not None:
            if not inv.activo or inv.cantidad_disponible <= 0:
                raise serializers.ValidationError(
                    {"producto_id": "Este producto está agotado en la sede seleccionada."}
                )
            if nueva_cantidad > inv.cantidad_disponible:
                raise serializers.ValidationError(
                    {
                        "cantidad": (
                            f"Solo hay {inv.cantidad_disponible} unidades disponibles "
                            "en esta sede."
                        )
                    }
                )

        attrs["producto"] = producto
        attrs["sede"] = sede
        return attrs


class CarritoUpdateItemSerializer(serializers.Serializer):
    """Valida la actualización directa de la cantidad de un ítem en el carrito (HU-C2)."""

    cantidad = serializers.IntegerField(min_value=0, max_value=20)


class PedidoEstadoUpdateSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=Pedido.Estado.choices)


class HistorialEstadoPedidoSerializer(serializers.ModelSerializer):
    usuario_id = serializers.IntegerField(read_only=True)
    usuario_username = serializers.CharField(
        source="usuario.username",
        read_only=True,
    )

    class Meta:
        model = HistorialEstadoPedido
        fields = [
            "id",
            "estado_anterior",
            "estado_nuevo",
            "usuario_id",
            "usuario_username",
            "rol_usuario",
            "fecha_hora",
        ]
        read_only_fields = fields


class PedidoEstadoRespuestaSerializer(serializers.Serializer):
    id_pedido = serializers.IntegerField()
    sede_id = serializers.IntegerField()
    estado_anterior = serializers.CharField()
    estado_actual = serializers.CharField()
    fecha_cambio = serializers.DateTimeField()
    timestamps_por_etapa = serializers.DictField(child=serializers.DateTimeField())
    historial = HistorialEstadoPedidoSerializer(many=True)
