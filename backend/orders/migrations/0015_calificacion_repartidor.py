from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0014_normalize_pedido_estado_flujo"),
    ]

    operations = [
        migrations.AddField(
            model_name="pedido",
            name="calificacion_repartidor",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="pedido",
            name="observacion_repartidor",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddConstraint(
            model_name="pedido",
            constraint=models.CheckConstraint(
                condition=(
                    Q(calificacion_repartidor__isnull=True)
                    | Q(calificacion_repartidor__gte=1, calificacion_repartidor__lte=5)
                ),
                name="pedido_calificacion_repartidor_1_5",
            ),
        ),
    ]
