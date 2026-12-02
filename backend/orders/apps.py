from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"

    def ready(self):
        from .notifications import _on_pedido_estado_cambiado
        from .signals import pedido_estado_cambiado

        pedido_estado_cambiado.connect(
            _on_pedido_estado_cambiado,
            dispatch_uid="orders_hu_g2_correo_cambio_estado",
        )
