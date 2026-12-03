from rest_framework import serializers
from orders.models import Sede


class UbicacionSerializer(serializers.Serializer):
    latitud_entrega = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-90, max_value=90, required=False, allow_null=True)
    longitud_entrega = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-180, max_value=180, required=False, allow_null=True)

    def validate(self, attrs):
        if (attrs.get("latitud_entrega") is None) != (attrs.get("longitud_entrega") is None):
            raise serializers.ValidationError({"ubicacion": "Indica tanto la latitud como la longitud de entrega."})
        return super().validate(attrs)


class DisponibilidadSerializer(UbicacionSerializer):
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all())
    direccion_entrega = serializers.CharField(max_length=150)


class AlternativaSerializer(serializers.Serializer):
    sede = serializers.IntegerField()
    nombre_sede = serializers.CharField()


class DisponibilidadRespuestaSerializer(serializers.Serializer):
    disponible = serializers.BooleanField()
    codigo = serializers.CharField()
    detail = serializers.CharField()
    sede = serializers.IntegerField()
    nombre_sede = serializers.CharField()
    requiere_ubicacion = serializers.BooleanField()
    alternativas = AlternativaSerializer(many=True)
