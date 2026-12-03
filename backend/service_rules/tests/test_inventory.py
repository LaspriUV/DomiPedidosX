from rest_framework.test import APITestCase
from orders.models import Inventario, Producto
from .fixtures import prepare


class InventarioSprint3Tests(APITestCase):
    def setUp(self):
        prepare(self)
        self.client.force_authenticate(self.operator)
        self.url = f'/api/management/inventory/{self.inventory.pk}/'

    def test_edicion_persiste_fecha_y_alerta_identifica_producto_y_sede(self):
        before = self.client.get(self.url).data
        response = self.client.patch(self.url, {'cantidad_disponible': 3, 'stock_minimo': 5, 'stock_maximo': 100, 'version': before['actualizado_en']}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.cantidad_disponible, 3)
        after = self.client.get(self.url).data
        self.assertTrue(after['stock_bajo'])
        self.assertNotEqual(before['actualizado_en'], after['actualizado_en'])
        alerts = self.client.get('/api/management/inventory/alerts/').data
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]['nombre_producto'], 'Pizza')
        self.assertEqual(alerts[0]['nombre_sede'], 'Centro')
        self.client.patch(self.url, {'cantidad_disponible': 30}, format='json')
        self.assertEqual(self.client.get('/api/management/inventory/alerts/').data, [])

    def test_stock_igual_al_minimo_y_cero_generan_alerta(self):
        for count, level in [(5, 'stock_bajo'), (0, 'agotado')]:
            self.client.patch(self.url, {'cantidad_disponible': count}, format='json')
            self.assertEqual(self.client.get('/api/management/inventory/alerts/').data[0]['nivel'], level)

    def test_formulario_viejo_no_sobrescribe_venta_o_ajuste_reciente(self):
        version = self.client.get(self.url).data['actualizado_en']
        self.inventory.cantidad_disponible = 18
        self.inventory.save(update_fields=['cantidad_disponible'])
        response = self.client.patch(self.url, {'cantidad_disponible': 50, 'version': version}, format='json')
        self.assertEqual(response.status_code, 409)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.cantidad_disponible, 18)

    def test_rechaza_negativos_decimales_y_rangos_sin_modificar_inventario(self):
        for payload in ({'cantidad_disponible': -1}, {'cantidad_disponible': '1.5'},
                        {'stock_minimo': -1}, {'stock_minimo': 101, 'stock_maximo': 100},
                        {'cantidad_disponible': 101, 'stock_maximo': 100}):
            with self.subTest(payload=payload):
                self.assertEqual(self.client.patch(self.url, payload, format='json').status_code, 400)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.cantidad_disponible, 20)

    def test_aislamiento_de_sede_e_inactivos(self):
        product = Producto.objects.create(sede=self.other, codigo_de_barras='otra', nombre_producto='Otra', precio_compra=1, precio_venta=2)
        inventory = Inventario.objects.create(sede=self.other, producto=product, cantidad_disponible=0)
        self.assertEqual(self.client.patch(f'/api/management/inventory/{inventory.pk}/', {'cantidad_disponible': 30}, format='json').status_code, 404)
        self.assertEqual(self.client.get('/api/management/inventory/alerts/').data, [])
        self.client.patch(self.url, {'cantidad_disponible': 0, 'activo': False}, format='json')
        self.assertEqual(self.client.get('/api/management/inventory/alerts/').data, [])
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.patch(self.url, {'cantidad_disponible': 30}, format='json').status_code, 403)
