from django.conf import settings
from django.db import models


CLIENTE_FINAL_CORREO = "cliente-final@domipedidosx.invalid"


class RegistroPedido(models.Model):
    class Modalidad(models.TextChoices):
        DOMICILIO = "domicilio", "Domicilio"
        MOSTRADOR = "mostrador", "Mostrador"

    class MetodoPago(models.TextChoices):
        EFECTIVO = "efectivo", "Efectivo"
        TARJETA = "tarjeta", "Tarjeta"
        TRANSFERENCIA = "transferencia", "Transferencia"

    pedido = models.OneToOneField(
        "orders.Pedido", primary_key=True, on_delete=models.CASCADE, related_name="registro_entrada"
    )
    operador_creador = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    modalidad = models.CharField(max_length=12, choices=Modalidad.choices)
    metodo_pago = models.CharField(max_length=16, choices=MetodoPago.choices)
    cliente_final = models.BooleanField(default=False)
    contacto_nombre = models.CharField(max_length=100, blank=True)
    contacto_telefono = models.CharField(max_length=20, blank=True)

    class Meta:
        db_table = "registro_entrada_pedido"
