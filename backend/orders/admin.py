from django.contrib import admin

from .models import (
    Administrador,
    Ciudad,
    Cliente,
    Departamento,
    DetallePedido,
    Empleado,
    Factura,
    Inventario,
    Pedido,
    Producto,
    Repartidor,
    Sede,
)

admin.site.register(
    [
        Administrador,
        Ciudad,
        Cliente,
        Departamento,
        DetallePedido,
        Empleado,
        Factura,
        Inventario,
        Pedido,
        Producto,
        Repartidor,
        Sede,
    ]
)

from .models import Categoria, PerfilPersonal

@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "sede", "activo"]
    list_filter = ["sede", "activo"]
    search_fields = ["nombre"]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields["sede"].required = True
        form.base_fields["descripcion"].required = True
        return form

@admin.register(PerfilPersonal)
class PerfilPersonalAdmin(admin.ModelAdmin):
    list_display = ["usuario", "rol", "sede"]
    list_filter = ["rol", "sede"]


from .models import Notificacion, Promocion, TopeCapacidadSede, UsoPromocion  # noqa: E402


@admin.register(TopeCapacidadSede)
class TopeCapacidadSedeAdmin(admin.ModelAdmin):
    list_display = [
        "sede",
        "nombre_franja",
        "hora_inicio",
        "hora_fin",
        "max_pedidos_simultaneos",
        "activo",
    ]
    list_filter = ["sede", "activo"]


@admin.register(Promocion)
class PromocionAdmin(admin.ModelAdmin):
    list_display = [
        "codigo",
        "nombre",
        "tipo_descuento",
        "valor_descuento",
        "sede",
        "fecha_inicio",
        "fecha_fin",
        "cupo_maximo_diario",
        "activo",
    ]
    list_filter = ["activo", "tipo_descuento", "sede"]
    search_fields = ["codigo", "nombre"]


admin.site.register([UsoPromocion, Notificacion])
