from django.contrib import admin
from .models import ConfiguracionServicio, UbicacionEntrega, ZonaCobertura


@admin.register(ConfiguracionServicio)
class ConfiguracionServicioAdmin(admin.ModelAdmin):
    list_display = [
        "sede",
        "validar_cobertura",
        "max_pedidos_activos",
        "capacidad_cocina",
        "minutos_reparto",
    ]
    list_select_related = ["sede"]


@admin.register(ZonaCobertura)
class ZonaCoberturaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "sede", "radio_km", "activa"]
    list_filter = ["sede", "activa"]
    list_select_related = ["sede"]


@admin.register(UbicacionEntrega)
class UbicacionEntregaAdmin(admin.ModelAdmin):
    list_display = ["pedido", "latitud", "longitud"]
    readonly_fields = ["pedido", "latitud", "longitud"]

    def has_add_permission(self, request):
        return False