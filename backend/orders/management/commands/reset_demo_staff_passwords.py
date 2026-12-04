import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from orders.models import PerfilPersonal, Repartidor


class Command(BaseCommand):
    help = "Rota las contraseñas de las cuentas demo de cocina y repartidor."

    def handle(self, *args, **options):
        User = get_user_model()
        account_specs = (
            ("cocina_demo", "kitchen"),
            ("repartidor_demo", "courier"),
        )
        credentials = []

        with transaction.atomic():
            for username, expected_role in account_specs:
                try:
                    user = User.objects.get(username=username)
                except User.DoesNotExist as exc:
                    raise CommandError(
                        f"No existe la cuenta {username}; no se cambiaron contraseñas."
                    ) from exc

                if not user.is_active or not user.is_staff:
                    raise CommandError(
                        f"La cuenta {username} no está activa como personal; "
                        "no se cambiaron contraseñas."
                    )

                try:
                    profile = PerfilPersonal.objects.select_related("sede").get(
                        usuario=user
                    )
                except PerfilPersonal.DoesNotExist as exc:
                    raise CommandError(
                        f"La cuenta {username} no tiene PerfilPersonal; "
                        "no se cambiaron contraseñas."
                    ) from exc

                if (
                    profile.rol != expected_role
                    or profile.sede.nombre_sede.casefold() != "sede laureles"
                ):
                    raise CommandError(
                        f"La cuenta {username} no tiene el rol o sede esperados; "
                        "no se cambiaron contraseñas."
                    )

                if expected_role == "courier":
                    try:
                        courier = Repartidor.objects.get(usuario=user)
                    except Repartidor.DoesNotExist as exc:
                        raise CommandError(
                            "repartidor_demo no tiene perfil operativo; "
                            "no se cambiaron contraseñas."
                        ) from exc
                    if courier.sede_id != profile.sede_id:
                        raise CommandError(
                            "El perfil operativo del repartidor está en otra sede; "
                            "no se cambiaron contraseñas."
                        )

                password = secrets.token_urlsafe(24)
                user.set_password(password)
                user.save(update_fields=["password"])
                credentials.append((username, password))

        self.stdout.write(
            self.style.SUCCESS("Contraseñas rotadas. Guárdalas de forma segura:")
        )
        for username, password in credentials:
            self.stdout.write(f"Usuario: {username} | Contraseña: {password}")
