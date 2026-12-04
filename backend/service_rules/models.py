"""Dependencias de HU-E11/E13, aisladas del catálogo y del despacho del equipo."""
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class ConfiguracionServicio(models.Model):
    sede = models.OneToOneField("orders.Sede", on_delete=models.CASCADE, related_name="servicio")
    validar_cobertura = models.BooleanField(default=False)
    capacidad_cocina = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Pedidos simultáneos en cocina (pendientes + preparando). Vacío: sin configurar; cero: sin capacidad.",
    )
    minutos_reparto = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(1), MaxValueValidator(240)],
        help_text="Minutos orientativos de reparto cuando el pedido aún no tiene una ETA calculada.",
    )
    max_pedidos_activos = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Vacío: sin límite. Cero: sede sin capacidad. Cuenta pedidos no entregados ni cancelados.",
    )

    class Meta:
        db_table = "servicio_configuracion"
        verbose_name_plural = "Configuraciones de servicio"

    def __str__(self):
        return self.sede.nombre_sede

class ZonaCobertura(models.Model):
    sede = models.ForeignKey("orders.Sede", on_delete=models.CASCADE, related_name="zonas_cobertura")
    nombre = models.CharField(max_length=80)
    latitud = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitud = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    radio_km = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(200)])
    valor_minimo_pedido = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "servicio_zona_cobertura"
        ordering = ["nombre", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["sede", "nombre"], name="uq_servicio_zona_nombre"),
            models.CheckConstraint(condition=models.Q(latitud__gte=-90, latitud__lte=90), name="zona_latitud_valida"),
            models.CheckConstraint(condition=models.Q(longitud__gte=-180, longitud__lte=180), name="zona_longitud_valida"),
            models.CheckConstraint(condition=models.Q(radio_km__gt=0, radio_km__lte=200), name="zona_radio_valido"),
            models.CheckConstraint(condition=models.Q(valor_minimo_pedido__gte=0), name="zona_valor_minimo_valido"),
        ]
        
    def __str__(self):
        return f"{self.sede.nombre_sede} · {self.nombre}"


class UbicacionEntrega(models.Model):
    pedido = models.OneToOneField("orders.Pedido", primary_key=True, on_delete=models.CASCADE, related_name="ubicacion_entrega")
    latitud = models.DecimalField(max_digits=9, decimal_places=6)
    longitud = models.DecimalField(max_digits=9, decimal_places=6)

    class Meta:
        db_table = "servicio_ubicacion_entrega"
