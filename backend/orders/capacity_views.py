"""Vistas y serializadores para gestión de topes de capacidad por sede y franja (HU-E1, HU-E3)."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .capacity_service import evaluar_capacidad_sede, sugerir_alternativas
from .catalog_views import branch_param
from .models import Sede, TopeCapacidadSede
from .permissions import IsAdministrator, IsOrderManager, branch_of, role_of


class TopeCapacidadSedeSerializer(serializers.ModelSerializer):
    """Serializer CRUD para topes de pedidos simultáneos por sede y franja (HU-E1)."""

    sede_nombre = serializers.CharField(source="sede.nombre_sede", read_only=True)

    class Meta:
        model = TopeCapacidadSede
        fields = [
            "id",
            "sede",
            "sede_nombre",
            "nombre_franja",
            "hora_inicio",
            "hora_fin",
            "max_pedidos_simultaneos",
            "umbral_alerta_porcentaje",
            "activo",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = ["id", "sede_nombre", "creado_en", "actualizado_en"]

    def validate_nombre_franja(self, value):
        limpio = (value or "").strip()
        if not limpio:
            raise serializers.ValidationError("Indica un nombre para la franja horaria.")
        return limpio

    def validate_max_pedidos_simultaneos(self, value):
        if value < 1:
            raise serializers.ValidationError(
                "El máximo de pedidos simultáneos debe ser al menos 1."
            )
        return value

    def validate_umbral_alerta_porcentaje(self, value):
        if value < 1 or value > 100:
            raise serializers.ValidationError(
                "El umbral de alerta debe estar entre 1 y 100."
            )
        return value

    def validate(self, attrs):
        sede = attrs.get("sede", getattr(self.instance, "sede", None))
        hora_inicio = attrs.get(
            "hora_inicio", getattr(self.instance, "hora_inicio", None)
        )
        hora_fin = attrs.get("hora_fin", getattr(self.instance, "hora_fin", None))
        activo = attrs.get("activo", getattr(self.instance, "activo", True))

        if hora_inicio is not None and hora_fin is not None and hora_inicio >= hora_fin:
            raise serializers.ValidationError(
                {"hora_fin": "La hora de fin debe ser posterior a la hora de inicio."}
            )

        if sede and activo and hora_inicio is not None and hora_fin is not None:
            solapadas = TopeCapacidadSede.objects.filter(
                sede=sede,
                activo=True,
                hora_inicio__lt=hora_fin,
                hora_fin__gt=hora_inicio,
            )
            if self.instance is not None:
                solapadas = solapadas.exclude(pk=self.instance.pk)
            if solapadas.exists():
                raise serializers.ValidationError(
                    {
                        "hora_inicio": (
                            "Esta franja horaria se solapa con otra franja activa "
                            "de la misma sede."
                        )
                    }
                )

        return attrs


class CapacityLimitListCreateView(generics.ListCreateAPIView):
    """
    Lista o registra topes de capacidad por sede y franja horaria (HU-E1).
    - GET: Administradores ven todas las sedes (o filtran por ?sede=); operadores ven su sede.
    - POST: Exclusivo para administradores.
    """

    serializer_class = TopeCapacidadSedeSerializer

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated(), IsOrderManager()]
        return [permissions.IsAuthenticated(), IsAdministrator()]

    def get_queryset(self):
        qs = TopeCapacidadSede.objects.select_related("sede").all()
        if role_of(self.request.user) == "operator":
            qs = qs.filter(sede_id=branch_of(self.request.user))
        branch = branch_param(self.request)
        if branch:
            qs = qs.filter(sede_id=branch)
        activo = self.request.query_params.get("activo")
        if activo in {"true", "false"}:
            qs = qs.filter(activo=(activo == "true"))
        return qs


class CapacityLimitDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Consulta, modifica o elimina un tope de capacidad por sede y franja (HU-E1).
    - GET: Operadores (su sede) y administradores.
    - PUT/PATCH/DELETE: Exclusivo para administradores.
    """

    serializer_class = TopeCapacidadSedeSerializer

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated(), IsOrderManager()]
        return [permissions.IsAuthenticated(), IsAdministrator()]

    def get_queryset(self):
        qs = TopeCapacidadSede.objects.select_related("sede").all()
        if role_of(self.request.user) == "operator":
            qs = qs.filter(sede_id=branch_of(self.request.user))
        return qs


class BranchCapacityStatusView(APIView):
    """
    Consulta el estado de capacidad en tiempo real de una sede y las alternativas
    disponibles si se encuentra saturada (HU-E1, HU-E3).
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Capacidad"],
        summary="Consultar capacidad actual de una sede y alternativas",
        responses={
            200: OpenApiResponse(description="Estado de capacidad y alternativas."),
            404: OpenApiResponse(description="Sede no encontrada."),
        },
    )
    def get(self, request, pk=None, sede_id=None):
        branch_id = pk if pk is not None else sede_id
        try:
            sede = Sede.objects.select_related("ciudad").get(pk=branch_id)
        except Sede.DoesNotExist:
            return Response(
                {"detail": "Sede no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            )

        estado = evaluar_capacidad_sede(sede)
        estado["en_horario"] = sede.esta_en_horario()
        estado["alternativas"] = (
            sugerir_alternativas(sede) if not estado["disponible"] else None
        )
        return Response(estado, status=status.HTTP_200_OK)