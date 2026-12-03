from rest_framework import serializers
from orders.models import Pedido, Repartidor, Sede
from service_rules.models import ZonaCobertura


def supported_day(value):
    if value.year == 9999:
        raise serializers.ValidationError('La fecha está fuera del rango admitido.')
    return value


class SearchInput(serializers.Serializer):
    desde = serializers.DateField(required=False, validators=[supported_day])
    hasta = serializers.DateField(required=False, validators=[supported_day])
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all(), required=False)
    estado = serializers.ChoiceField(choices=Pedido.Estado.choices, required=False)
    repartidor = serializers.PrimaryKeyRelatedField(queryset=Repartidor.objects.all(), required=False)
    zona = serializers.PrimaryKeyRelatedField(queryset=ZonaCobertura.objects.select_related('sede'), required=False)
    q = serializers.CharField(max_length=100, required=False, allow_blank=True)
    pagina = serializers.IntegerField(min_value=1, max_value=1000000, default=1)

    def validate(self, attrs):
        if attrs.get('desde') and attrs.get('hasta') and attrs['desde'] > attrs['hasta']:
            raise serializers.ValidationError({'hasta': 'La fecha final debe ser igual o posterior a la inicial.'})
        if attrs.get('zona') and attrs.get('sede') and attrs['zona'].sede_id != attrs['sede'].pk:
            raise serializers.ValidationError({'zona': 'La zona debe pertenecer a la sede seleccionada.'})
        return attrs


class DashboardInput(serializers.Serializer):
    fecha = serializers.DateField(required=False, validators=[supported_day])
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all(), required=False)


class KitchenInput(serializers.Serializer):
    sede = serializers.PrimaryKeyRelatedField(queryset=Sede.objects.all())
