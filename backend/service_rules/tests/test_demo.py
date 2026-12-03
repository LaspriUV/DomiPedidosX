from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from orders.models import Inventario, Pedido, Sede


class DemoTests(TestCase):
    @patch.dict('os.environ', {'DOMI_DEMO_PASSWORD': 'ClavePrueba-489!'})
    def test_repetir_demo_no_duplica_ni_restablece_inventario_o_contrasena(self):
        call_command('seed_sprint3_demo', stdout=StringIO())
        inventory = Inventario.objects.get(sede__nombre_sede='Demo S3 Centro')
        inventory.cantidad_disponible = 40
        inventory.save()
        operator = get_user_model().objects.get(username='s3.operador')
        operator.set_password('NuevaClave-987!')
        operator.save()
        call_command('seed_sprint3_demo', stdout=StringIO())
        inventory.refresh_from_db()
        operator.refresh_from_db()
        self.assertEqual(inventory.cantidad_disponible, 40)
        self.assertTrue(operator.check_password('NuevaClave-987!'))
        self.assertEqual(Sede.objects.count(), 2)
        self.assertEqual(Pedido.objects.count(), 1)
        self.assertEqual(get_user_model().objects.count(), 2)
