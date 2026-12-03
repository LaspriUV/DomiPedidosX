from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .coverage_service import validar_cobertura_direccion
from .models import PerfilPersonal, PerfilTrabajador, Sede
from service_rules.models import ZonaCobertura


class EsAdministradorSede(permissions.BasePermission):
    """Permite gestionar zonas de cobertura solo a administradores o superusuarios."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.is_staff:
            return True
        es_admin_trabajador = PerfilTrabajador.objects.filter(
            usuario=user, rol=PerfilTrabajador.Rol.ADMINISTRADOR
        ).exists()
        es_admin_personal = PerfilPersonal.objects.filter(
            usuario=user, rol="admin"
        ).exists()
        return es_admin_trabajador or es_admin_personal


class ZonaCoberturaSerializer(serializers.ModelSerializer):
    sede_nombre = serializers.CharField(source="sede.nombre_sede", read_only=True)

    class Meta:
        model = ZonaCobertura
        fields = [
            "id",
            "sede",
            "sede_nombre",
            "nombre",
            "latitud_centro",
            "longitud_centro",
            "radio_km",
            "tarifa_domicilio",
            "tiempo_estimado_minutos",
            "activo",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = ["id", "sede_nombre", "creado_en", "actualizado_en"]

    def validate_latitud_centro(self, value):
        if value < -90 or value > 90:
            raise serializers.ValidationError("La latitud debe estar entre -90 y 90.")
        return value

    def validate_longitud_centro(self, value):
        if value < -180 or value > 180:
            raise serializers.ValidationError("La longitud debe estar entre -180 y 180.")
        return value


class ValidarCoberturaInputSerializer(serializers.Serializer):
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all())
    latitud = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitud = serializers.DecimalField(max_digits=9, decimal_places=6)


class ZonaCoberturaListCreateView(generics.ListCreateAPIView):
    """HU-E5: Listar y crear zonas de cobertura por sede."""
    serializer_class = ZonaCoberturaSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.IsAuthenticated()]
        return [EsAdministradorSede()]

    def get_queryset(self):
        qs = ZonaCobertura.objects.select_related("sede").all()
        sede_id = self.request.query_params.get("sede")
        solo_activas = self.request.query_params.get("solo_activas")
        if sede_id:
            qs = qs.filter(sede_id=sede_id)
        if solo_activas in ("true", "1", "yes"):
            qs = qs.filter(activo=True)
        return qs


class ZonaCoberturaDetailView(generics.RetrieveUpdateDestroyAPIView):
    """HU-E5: Consultar, editar o eliminar una zona de cobertura."""
    queryset = ZonaCobertura.objects.select_related("sede").all()
    serializer_class = ZonaCoberturaSerializer
    permission_classes = [EsAdministradorSede]


class ValidarCoberturaView(APIView):
    """HU-E6: Verifica si una dirección georreferenciada está en cobertura de una sede."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ValidarCoberturaInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        sede = serializer.validated_data["sede"]
        latitud = serializer.validated_data["latitud"]
        longitud = serializer.validated_data["longitud"]

        resultado = validar_cobertura_direccion(sede, latitud, longitud)
        zona = resultado["zona"]

        return Response(
            {
                "sede_id": sede.pk,
                "sede_nombre": sede.nombre_sede,
                "tiene_zonas": resultado["tiene_zonas"],
                "en_cobertura": resultado["en_cobertura"],
                "distancia_km": resultado["distancia_km"],
                "tarifa_domicilio": (
                    str(resultado["tarifa_domicilio"])
                    if resultado["tarifa_domicilio"] is not None
                    else None
                ),
                "tiempo_estimado_minutos": resultado["tiempo_estimado_minutos"],
                "zona": ZonaCoberturaSerializer(zona).data if zona else None,
                "mensaje": resultado["mensaje"],
            },
            status=status.HTTP_200_OK,
        )