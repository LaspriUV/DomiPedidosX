import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("orders", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="RegistroPedido",
            fields=[
                ("pedido", models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE, primary_key=True,
                    related_name="registro_entrada", serialize=False, to="orders.pedido",
                )),
                ("operador_creador", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                    to=settings.AUTH_USER_MODEL,
                )),
                ("modalidad", models.CharField(
                    max_length=12, choices=[("domicilio", "Domicilio"), ("mostrador", "Mostrador")],
                )),
                ("metodo_pago", models.CharField(
                    max_length=16, choices=[("efectivo", "Efectivo"), ("tarjeta", "Tarjeta"),
                                           ("transferencia", "Transferencia")],
                )),
            ],
            options={"db_table": "registro_entrada_pedido"},
        ),
        migrations.RunSQL(
            "ALTER TABLE registro_entrada_pedido ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE registro_entrada_pedido DISABLE ROW LEVEL SECURITY",
        ),
    ]
