"""Vistas y serializadores para promociones y control de cupos diarios (HU-B16, HU-E10)."""

from decimal import Decimal

from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .catalog_views import branch_param
from .models import Promocion, Sede
from .permissions import IsOrderManager, branch_of, role_of
from .promotions_service import contar_usos_del_dia, validar_promocion_para_pedido


class PromocionSerializer(serializers.ModelSerializer):
    """Serializer de promociones con métricas de uso diario en tiempo real (HU-E10)."""

    sede_nombre = serializers.CharField(
        source="sede.nombre_sede", read_only=True, default=None
    )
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
            "tipo_descuento",
            "valor_descuento",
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
            "usos_hoy",
            "cupos_restantes_hoy",
            "disponible_hoy",
            "creado_en",
            "actualizado_en",
        ]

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
                "Ya existe una promoción registrada con este código."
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
                    {"valor_descuento": "El valor del descuento debe ser mayor a 0."}
                )
            if tipo == Promocion.TipoDescuento.PORCENTAJE and valor > Decimal("100"):
                raise serializers.ValidationError(
                    {"valor_descuento": "Un descuento porcentual no puede superar el 100%."}
                )

        request = self.context.get("request")
        if request is not None and role_of(request.user) == "operator":
            sede = attrs.get("sede", getattr(self.instance, "sede", None))
            sede_operador = branch_of(request.user)
            if sede is None or sede.pk != sede_operador:
                raise serializers.ValidationError(
                    {"sede": "Solo puedes gestionar promociones de tu sede asignada."}
                )

        return attrs


class PromotionValidateInputSerializer(serializers.Serializer):
    codigo = serializers.CharField(max_length=40)
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all())
    subtotal = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )


class ManagedPromotionListCreateView(generics.ListCreateAPIView):
    """Lista y crea promociones con vigencia y cupo máximo diario (HU-E10)."""

    permission_classes = [permissions.IsAuthenticated, IsOrderManager]
    serializer_class = PromocionSerializer

    def get_queryset(self):
        qs = Promocion.objects.select_related("sede").all()
        if role_of(self.request.user) == "operator":
            qs = qs.filter(sede_id=branch_of(self.request.user))
        branch = branch_param(self.request)
        if branch:
            qs = qs.filter(Q(sede_id=branch) | Q(sede__isnull=True))
        return qs


class ManagedPromotionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Consulta, edita o elimina una promoción (HU-E10)."""

    permission_classes = [permissions.IsAuthenticated, IsOrderManager]
    serializer_class = PromocionSerializer

    def get_queryset(self):
        qs = Promocion.objects.select_related("sede").all()
        if role_of(self.request.user) == "operator":
            qs = qs.filter(sede_id=branch_of(self.request.user))
        return qs


class PublicPromotionListView(APIView):
    """Devuelve promociones vigentes y con cupo diario disponible (HU-E10)."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Promociones"],
        summary="Listar promociones vigentes con cupo diario disponible",
        responses={200: PromocionSerializer(many=True)},
    )
    def get(self, request):
        hoy = timezone.localdate()
        qs = Promocion.objects.select_related("sede").filter(
            activo=True,
            fecha_inicio__lte=hoy,
            fecha_fin__gte=hoy,
        )
        branch = branch_param(request)
        if branch:
            qs = qs.filter(Q(sede_id=branch) | Q(sede__isnull=True))

        disponibles = [
            promo
            for promo in qs
            if contar_usos_del_dia(promo, fecha=hoy) < promo.cupo_maximo_diario
        ]
        return Response(PromocionSerializer(disponibles, many=True).data)


class PromotionValidateView(APIView):
    """Valida si un código de promoción puede aplicarse hoy según su cupo diario (HU-E10)."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["Promociones"],
        summary="Validar cupo diario y vigencia de una promoción",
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
        )
        subtotal = serializer.validated_data["subtotal"]
        return Response(
            {
                "valida": True,
                "codigo": promocion.codigo,
                "nombre": promocion.nombre,
                "tipo_descuento": promocion.tipo_descuento,
                "valor_descuento": f"{promocion.valor_descuento:.2f}",
                "descuento_calculado": f"{descuento:.2f}",
                "total_con_descuento": f"{(subtotal - descuento):.2f}",
                "cupos_restantes_hoy": cupos_restantes,
                "cupo_maximo_diario": promocion.cupo_maximo_diario,
            },
            status=status.HTTP_200_OK,
        )
