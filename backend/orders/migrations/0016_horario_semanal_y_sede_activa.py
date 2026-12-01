from datetime import time

from django.db import migrations, models

import orders.models


def configurar_horario_semanal(apps, schema_editor):
    Sede = apps.get_model("orders", "Sede")
    Sede.objects.using(schema_editor.connection.alias).all().update(
        activa=True,
        dias_atencion=[2, 3, 4, 5, 6],
        horario_atencion_apertura=time(16, 0),
        horario_atencion_cierre=time(23, 0),
    )


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0015_calificacion_repartidor"),
    ]

    operations = [
        migrations.AddField(
            model_name="sede",
            name="activa",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="sede",
            name="dias_atencion",
            field=models.JSONField(default=orders.models.dias_atencion_por_defecto),
        ),
        migrations.RunPython(configurar_horario_semanal, migrations.RunPython.noop),
    ]
