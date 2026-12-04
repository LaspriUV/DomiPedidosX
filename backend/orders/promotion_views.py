"""Vistas y serializadores para promociones y combos (HU-B16, HU-E10)."""

from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .catalog_views import branch_param, in_branch, public_products
from .models import Producto, Promocion, PromocionProducto, Sede
from .permissions import IsOrderManager, branch_of, role_of
from .promotions_service import contar_usos_del_dia, validar_promocion_para_pedido


class PromocionProductoSerializer(serializers.ModelSerializer):
    producto_id = serializers.PrimaryKeyRelatedField(
        source="producto",
        queryset=Producto.objects.all(),
    )
    nombre_producto = serializers.CharField(
        source="producto.nombre_producto", read_only=True
    )
    precio_unitario = serializers.DecimalField(
        source="producto.precio_venta",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    cantidad = serializers.IntegerField(min_value=1, max_value=20, default=1)

    class Meta:
        model = PromocionProducto
        fields = ["producto_id", "nombre_producto", "precio_unitario", "cantidad"]


class PromocionSerializer(serializers.ModelSerializer):
    """Serializer de promociones y combos con vigencia y cupo diario (HU-B16, HU-E10)."""

    sede_nombre = serializers.CharField(
        source="sede.nombre_sede", read_only=True, default=None
    )
    productos_combo = PromocionProductoSerializer(many=True, required=False)
    precio_regular_combo = serializers.SerializerMethodField()
    usos_hoy = serializers.SerializerMethodField()
    cupos_restantes_hoy = serializers.SerializerMethodField()
    disponible_hoy = serializers.SerializerMethodField()

    class Meta:
        model = Promocion
        fields = [
            "id",
            "nombre",
            "codigo",
            "descripcion",
            "tipo_estrategia",
            "tipo_descuento",
            "valor_descuento",
            "acumulable",
            "productos_combo",
            "precio_regular_combo",
            "sede",
            "sede_nombre",
            "fecha_inicio",
            "fecha_fin",
            "cupo_maximo_diario",
            "activo",
            "usos_hoy",
            "cupos_restantes_hoy",
            "disponible_hoy",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = [
            "id",
            "sede_nombre",
            "precio_regular_combo",
            "usos_hoy",
            "cupos_restantes_hoy",
            "disponible_hoy",
            "creado_en",
            "actualizado_en",
        ]

    def get_precio_regular_combo(self, obj) -> str | None:
        if obj.tipo_estrategia != Promocion.TipoEstrategia.COMBO:
            return None
        total = sum(
            (item.producto.precio_venta * item.cantidad for item in obj.productos_combo.all()),
            Decimal("0.00"),
        )
        return f"{total:.2f}"

    def get_usos_hoy(self, obj) -> int:
        return contar_usos_del_dia(obj)

    def get_cupos_restantes_hoy(self, obj) -> int:
        return max(obj.cupo_maximo_diario - contar_usos_del_dia(obj), 0)

    def get_disponible_hoy(self, obj) -> bool:
        return obj.esta_vigente() and self.get_cupos_restantes_hoy(obj) > 0

    def validate_codigo(self, value):
        limpio = (value or "").strip().upper()
        if not limpio:
            raise serializers.ValidationError("El código de promoción es obligatorio.")
        qs = Promocion.objects.filter(codigo__iexact=limpio)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                "Ya existe una promoción o combo registrado con este código."
            )
        return limpio

    def validate_cupo_maximo_diario(self, value):
        if value < 1:
            raise serializers.ValidationError(
                "El cupo máximo diario debe ser al menos 1."
            )
        return value

    def validate(self, attrs):
        fecha_inicio = attrs.get(
            "fecha_inicio", getattr(self.instance, "fecha_inicio", None)
        )
        fecha_fin = attrs.get("fecha_fin", getattr(self.instance, "fecha_fin", None))
        if fecha_inicio and fecha_fin and fecha_inicio > fecha_fin:
            raise serializers.ValidationError(
                {"fecha_fin": "La fecha de fin debe ser igual o posterior a la fecha de inicio."}
            )

        request = self.context.get("request")
        if request is not None and role_of(request.user) == "operator":
            sede_operador = branch_of(request.user)
            if sede_operador is None:
                raise serializers.ValidationError(
                    {"sede": "No tienes una sede asignada."}
                )
            if self.instance is None:
                sede = attrs.get("sede")
                if sede is None:
                    sede_obj = Sede.objects.filter(pk=sede_operador).first()
                    if sede_obj is None:
                        raise serializers.ValidationError(
                            {"sede": "La sede asignada no existe."}
                        )
                    attrs["sede"] = sede_obj
                elif sede.pk != sede_operador:
                    raise serializers.ValidationError(
                        {"sede": "Solo puedes gestionar promociones y combos de tu sede asignada."}
                    )
            else:
                if self.instance.sede_id != sede_operador:
                    raise serializers.ValidationError(
                        {"sede": "Solo puedes gestionar promociones y combos de tu sede asignada."}
                    )
                if "sede" in attrs and (
                    attrs["sede"] is None or attrs["sede"].pk != sede_operador
                ):
                    raise serializers.ValidationError(
                        {"sede": "No puedes trasladar una promoción a otra sede."}
                    )

        sede_final = attrs.get("sede", getattr(self.instance, "sede", None))
        estrategia = attrs.get(
            "tipo_estrategia",
            getattr(self.instance, "tipo_estrategia", Promocion.TipoEstrategia.PROMOCION),
        )
        tipo = attrs.get(
            "tipo_descuento",
            getattr(self.instance, "tipo_descuento", Promocion.TipoDescuento.PORCENTAJE),
        )
        valor = attrs.get(
            "valor_descuento", getattr(self.instance, "valor_descuento", None)
        )

        if valor is not None:
            if valor <= 0:
                raise serializers.ValidationError(
                    {"valor_descuento": "El valor del beneficio debe ser mayor a 0."}
                )
            if tipo == Promocion.TipoDescuento.PORCENTAJE and valor > Decimal("100"):
                raise serializers.ValidationError(
                    {"valor_descuento": "Un descuento porcentual no puede superar el 100%."}
                )

        if tipo == Promocion.TipoDescuento.PRECIO_COMBO and estrategia != Promocion.TipoEstrategia.COMBO:
            raise serializers.ValidationError(
                {"tipo_descuento": "El tipo 'precio_combo' solo aplica para estrategias de tipo combo."}
            )

        productos_combo = attrs.get("productos_combo")
        if estrategia == Promocion.TipoEstrategia.COMBO:
            if productos_combo is None and self.instance is not None:
                existentes = list(self.instance.productos_combo.all())
            else:
                existentes = productos_combo or []

            if not existentes:
                raise serializers.ValidationError(
                    {"productos_combo": "Un combo debe incluir al menos un producto."}
                )

            if productos_combo is not None:
                vistos = set()
                valor_regular = Decimal("0.00")
                for item in productos_combo:
                    prod = item["producto"]
                    if prod.pk in vistos:
                        raise serializers.ValidationError(
                            {"productos_combo": "No repitas el mismo producto dentro del combo."}
                        )
                    vistos.add(prod.pk)
                    if not prod.activo:
                        raise serializers.ValidationError(
                            {
                                "productos_combo": (
                                    f"El producto '{prod.nombre_producto}' no está activo."
                                )
                            }
                        )
                    if sede_final is not None and not in_branch(
                        public_products(), sede_final.pk
                    ).filter(pk=prod.pk).exists():
                        raise serializers.ValidationError(
                            {
                                "productos_combo": (
                                    f"El producto '{prod.nombre_producto}' no pertenece a la sede del combo."
                                )
                            }
                        )
                    valor_regular += prod.precio_venta * item["cantidad"]

                if (
                    tipo == Promocion.TipoDescuento.PRECIO_COMBO
                    and valor is not None
                    and valor >= valor_regular
                ):
                    raise serializers.ValidationError(
                        {
                            "valor_descuento": (
                                f"El precio del combo (${valor}) debe ser menor a la suma "
                                f"individual de sus productos (${valor_regular})."
                            )
                        }
                    )

        return attrs

    def _guardar_productos_combo(self, promocion, productos_combo):
        if promocion.tipo_estrategia != Promocion.TipoEstrategia.COMBO:
            promocion.productos_combo.all().delete()
            return
        if productos_combo is None:
            return
        promocion.productos_combo.all().delete()
        PromocionProducto.objects.bulk_create(
            [
                PromocionProducto(
                    promocion=promocion,
                    producto=item["producto"],
                    cantidad=item["cantidad"],
                )
                for item in productos_combo
            ]
        )

    @transaction.atomic
    def create(self, validated_data):
        productos_combo = validated_data.pop("productos_combo", None)
        promocion = super().create(validated_data)
        self._guardar_productos_combo(promocion, productos_combo)
        return promocion

    @transaction.atomic
    def update(self, instance, validated_data):
        productos_combo = validated_data.pop("productos_combo", None)
        promocion = super().update(instance, validated_data)
        self._guardar_productos_combo(promocion, productos_combo)
        return promocion


class PromotionValidateInputSerializer(serializers.Serializer):
    codigo = serializers.CharField(max_length=40)
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all())
    subtotal = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
    items = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )


class ManagedPromotionListCreateView(generics.ListCreateAPIView):
    """Lista y crea promociones y combos con vigencia y cupo diario (HU-B16, HU-E10)."""

    permission_classes = [permissions.IsAuthenticated, IsOrderManager]
    serializer_class = PromocionSerializer

    def get_queryset(self):
        qs = (
            Promocion.objects.select_related("sede")
            .prefetch_related("productos_combo__producto")
            .all()
        )
        if role_of(self.request.user) == "operator":
            qs = qs.filter(sede_id=branch_of(self.request.user))
        branch = branch_param(self.request)
        if branch:
            qs = qs.filter(Q(sede_id=branch) | Q(sede__isnull=True))
        return qs


class ManagedPromotionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Consulta, edita o elimina una promoción o combo (HU-B16, HU-E10)."""

    permission_classes = [permissions.IsAuthenticated, IsOrderManager]
    serializer_class = PromocionSerializer

    def get_queryset(self):
        qs = (
            Promocion.objects.select_related("sede")
            .prefetch_related("productos_combo__producto")
            .all()
        )
        if role_of(self.request.user) == "operator":
            qs = qs.filter(sede_id=branch_of(self.request.user))
        return qs


class PublicPromotionListView(APIView):
    """Devuelve en el menú solo promociones y combos vigentes con cupo diario disponible (HU-B16)."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Promociones"],
        summary="Listar promociones y combos vigentes con cupo diario disponible",
        responses={200: PromocionSerializer(many=True)},
    )
    def get(self, request):
        hoy = timezone.localdate()
        qs = (
            Promocion.objects.select_related("sede")
            .prefetch_related("productos_combo__producto")
            .filter(
                activo=True,
                fecha_inicio__lte=hoy,
                fecha_fin__gte=hoy,
            )
            .filter(Q(sede__isnull=True) | Q(sede__activa=True))
        )
        branch = branch_param(request)
        if branch:
            if not Sede.objects.filter(pk=branch, activa=True).exists():
                return Response([], status=status.HTTP_200_OK)
            qs = qs.filter(Q(sede_id=branch) | Q(sede__isnull=True))

        disponibles = [
            promo
            for promo in qs
            if contar_usos_del_dia(promo, fecha=hoy) < promo.cupo_maximo_diario
        ]
        return Response(PromocionSerializer(disponibles, many=True).data)


class PromotionValidateView(APIView):
    """Valida si un código de promoción o combo puede aplicarse hoy (HU-B16, HU-E10)."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Promociones"],
        summary="Validar cupo diario, vigencia y beneficio de una promoción o combo",
        request=PromotionValidateInputSerializer,
        responses={
            200: OpenApiResponse(description="Promoción válida y descuento calculado."),
            400: OpenApiResponse(description="Promoción inválida, vencida o sin cupo diario."),
        },
    )
    def post(self, request):
        serializer = PromotionValidateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        promocion, descuento, cupos_restantes = validar_promocion_para_pedido(
            codigo=serializer.validated_data["codigo"],
            sede=serializer.validated_data["sede"],
            subtotal=serializer.validated_data["subtotal"],
            items=serializer.validated_data.get("items"),
        )
        subtotal = serializer.validated_data["subtotal"]
        return Response(
            {
                "valida": True,
                "codigo": promocion.codigo,
                "nombre": promocion.nombre,
                "tipo_estrategia": promocion.tipo_estrategia,
                "tipo_descuento": promocion.tipo_descuento,
                "valor_descuento": f"{promocion.valor_descuento:.2f}",
                "descuento_calculado": f"{descuento:.2f}",
                "total_con_descuento": f"{(subtotal - descuento):.2f}",
                "cupos_restantes_hoy": cupos_restantes,
                "cupo_maximo_diario": promocion.cupo_maximo_diario,
            },
            status=status.HTTP_200_OK,
        )