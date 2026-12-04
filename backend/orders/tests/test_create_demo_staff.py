from datetime import time
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase

from orders.models import (
    Ciudad,
    Departamento,
    PerfilPersonal,
    Repartidor,
    Sede,
)


class CreateDemoStaffCommandTests(TestCase):
    def setUp(self):
        departamento = Departamento.objects.create(nombre_departamento="Valle")
        ciudad = Ciudad.objects.create(
            nombre_ciudad="Cali",
            departamento=departamento,
        )
        self.sede = Sede.objects.create(
            nombre_sede="Sede Laureles",
            barrio_sede="Laureles",
            ciudad=ciudad,
            direccion="Calle 1 # 2-3",
            activa=True,
            dias_atencion=list(range(7)),
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )

    def test_crea_usuarios_con_roles_y_contrasenas_aleatorias(self):
        output = StringIO()

        call_command("create_demo_staff", stdout=output)

        credentials = {}
        for line in output.getvalue().splitlines():
            if line.startswith("Usuario: "):
                username, password = line.removeprefix("Usuario: ").split(
                    " | Contraseña: ", 1
                )
                credentials[username] = password

        User = get_user_model()
        kitchen = User.objects.get(username="cocina_demo")
        courier = User.objects.get(username="repartidor_demo")
        self.assertEqual(PerfilPersonal.objects.get(usuario=kitchen).rol, "kitchen")
        self.assertEqual(PerfilPersonal.objects.get(usuario=kitchen).sede, self.sede)
        self.assertEqual(PerfilPersonal.objects.get(usuario=courier).rol, "courier")
        self.assertEqual(PerfilPersonal.objects.get(usuario=courier).sede, self.sede)
        self.assertTrue(kitchen.check_password(credentials["cocina_demo"]))
        self.assertTrue(courier.check_password(credentials["repartidor_demo"]))
        self.assertNotEqual(
            credentials["cocina_demo"],
            credentials["repartidor_demo"],
        )
        self.assertEqual(Repartidor.objects.get(usuario=courier).sede, self.sede)

    def test_no_modifica_cuentas_si_ya_existe_un_nombre(self):
        User = get_user_model()
        existing = User.objects.create_user(
            username="cocina_demo",
            password="existing-password",
        )

        with self.assertRaises(CommandError):
            call_command("create_demo_staff", stdout=StringIO())

        existing.refresh_from_db()
        self.assertTrue(existing.check_password("existing-password"))
        self.assertFalse(User.objects.filter(username="repartidor_demo").exists())
