from django.dispatch import Signal

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .capacity_service import verificar_y_notificar_umbral_capacidad
from .models import Pedido

# Parámetros enviados al dispararse:
# sender=Pedido, pedido, estado_anterior, estado_nuevo, usuario, rol_usuario, timestamp, historial
pedido_estado_cambiado = Signal()

@receiver(post_save, sender=Pedido)
def evaluar_alerta_capacidad_al_crear_pedido(sender, instance, created, **kwargs):
    if not created:
        return
    transaction.on_commit(
        lambda: verificar_y_notificar_umbral_capacidad(instance.sede, pedido=instance)
    )