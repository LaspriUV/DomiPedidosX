import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from orders.models import PerfilPersonal, Repartidor, Sede


class Command(BaseCommand):
    help = "Crea las cuentas cocina_demo y repartidor_demo para Sede Laureles."

    @transaction.atomic
    def handle(self, *args, **options):
        sede = Sede.objects.filter(nombre_sede__iexact="Sede Laureles").first()
        if sede is None:
            raise CommandError("No existe una sede llamada Sede Laureles.")

        User = get_user_model()
        account_specs = (
            ("cocina_demo", "kitchen"),
            ("repartidor_demo", "courier"),
        )
        usernames = [username for username, _ in account_specs]
        if User.objects.filter(username__in=usernames).exists():
            raise CommandError(
                "Ya existe cocina_demo o repartidor_demo; no se modificó ninguna cuenta."
            )

        accounts = []
        for username, role in account_specs:
            password = secrets.token_urlsafe(24)
            user = User.objects.create_user(
                username=username,
                password=password,
                is_staff=True,
            )
            PerfilPersonal.objects.create(usuario=user, rol=role, sede=sede)
            accounts.append((username, password))

            if role == "courier":
                suffix = secrets.token_hex(4).upper()
                Repartidor.objects.create(
                    cedula_repartidor=f"DEMO-{suffix}",
                    nombre_repartidor="Repartidor",
                    apellido_repartidor="Demo",
                    telefono_repartidor=f"DEMO-{suffix}",
                    tipo_vehiculo="Moto",
                    placa_vehiculo=f"DM{suffix}",
                    estado_operativo=Repartidor.EstadoOperativo.DISPONIBLE,
                    sede=sede,
                    usuario=user,
                )

        self.stdout.write(self.style.SUCCESS(f"Cuentas creadas para la sede {sede.nombre_sede}:"))
        for username, password in accounts:
            self.stdout.write(f"Usuario: {username} | Contraseña: {password}")
