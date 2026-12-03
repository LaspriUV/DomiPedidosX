from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.test import APIClient, APITestCase

from orders.models import Pedido, Sede
from service_rules.models import ConfiguracionServicio, UbicacionEntrega, ZonaCobertura
from .fixtures import prepare


class DisponibilidadTests(APITestCase):
    def setUp(self):
        prepare(self)
        self.client.force_authenticate(self.user)

    def availability(self, **changes):
        return self.client.post('/api/orders/availability/', {**self.data, **changes}, format='json')

    def order(self, **changes):
        return self.client.post('/api/orders/', {**self.data, **changes}, format='json')

    def test_cobertura_bloquea_consulta_y_creacion_sin_descontar_stock(self):
        response = self.availability(latitud_entrega='4.711000', longitud_entrega='-74.072000')
        self.assertFalse(response.data['disponible'])
        self.assertEqual(response.data['codigo'], 'FUERA_DE_COBERTURA')
        response = self.order(latitud_entrega='4.711000', longitud_entrega='-74.072000')
        self.assertEqual(response.status_code, 409)
        self.assertIs(response.data['disponible'], False)
        self.assertEqual(Pedido.objects.count(), 0)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.cantidad_disponible, 20)

    def test_ubicacion_obligatoria_y_validacion_de_coordenadas(self):
        self.assertEqual(self.availability(latitud_entrega=None, longitud_entrega=None).data['codigo'], 'UBICACION_REQUERIDA')
        self.assertEqual(self.order(latitud_entrega=None, longitud_entrega=None).status_code, 409)
        for value in ('NaN', 'Infinity', '91', '-91', 'hola'):
            with self.subTest(value=value):
                self.assertEqual(self.availability(latitud_entrega=value).status_code, 400)
        self.assertEqual(self.order(longitud_entrega=None).status_code, 400)
        self.assertEqual(self.availability(direccion_entrega=' ').status_code, 400)

    def test_direccion_y_coordenadas_persisten_solo_al_confirmar(self):
        self.assertTrue(self.availability().data['disponible'])
        self.assertFalse(Pedido.objects.exists())
        response = self.order()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['latitud_entrega'], '3.451600')
        order = Pedido.objects.get(pk=response.data['id_pedido'])
        self.assertEqual(order.direccion_entrega, 'Calle 1')
        self.assertEqual(str(order.ubicacion_entrega.latitud), '3.451600')
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.cantidad_disponible, 18)

    def test_capacidad_y_alternativas_se_revalidan_en_confirmacion(self):
        ConfiguracionServicio.objects.filter(sede=self.branch).update(max_pedidos_activos=1)
        self.assertTrue(self.availability().data['disponible'])
        self.assertEqual(self.order().status_code, 201)
        result = self.availability().data
        self.assertEqual(result['codigo'], 'CAPACIDAD_ALCANZADA')
        self.assertEqual(result['alternativas'], [{'sede': self.other.pk, 'nombre_sede': 'Norte'}])
        self.assertEqual(self.order().status_code, 409)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_no_sugiere_sedes_llenas_cerradas_sin_cobertura_o_fuera_de_zona(self):
        ConfiguracionServicio.objects.filter(sede=self.branch).update(max_pedidos_activos=0)
        ConfiguracionServicio.objects.filter(sede=self.other).update(max_pedidos_activos=0)
        self.assertEqual(self.availability().data['alternativas'], [])
        ConfiguracionServicio.objects.filter(sede=self.other).update(max_pedidos_activos=None)
        with patch.object(Sede, 'esta_en_horario', lambda branch: branch.pk == self.branch.pk):
            self.assertEqual(self.availability().data['alternativas'], [])
        ZonaCobertura.objects.filter(sede=self.other).update(activa=False)
        self.assertEqual(self.availability().data['alternativas'], [])
        ZonaCobertura.objects.filter(sede=self.other).update(activa=True, latitud=0)
        self.assertEqual(self.availability().data['alternativas'], [])
        ConfiguracionServicio.objects.filter(sede=self.other).delete()
        self.assertEqual(self.availability().data['alternativas'], [])

    def test_cancelado_o_entregado_libera_cupo(self):
        ConfiguracionServicio.objects.filter(sede=self.branch).update(max_pedidos_activos=1)
        order = Pedido.objects.create(sede=self.branch, cliente=self.customer, direccion_entrega='Casa')
        for state in ('Pendiente', 'Preparando', 'En Camino'):
            order.estado_pedido = state
            order.save()
            self.assertFalse(self.availability().data['disponible'])
        for state in ('Cancelado', 'Entregado'):
            order.estado_pedido = state
            order.save()
            self.assertTrue(self.availability().data['disponible'])

    def test_configuracion_ausente_preserva_flujo_existente_y_zonas_vacias_bloquean(self):
        ZonaCobertura.objects.filter(sede=self.branch).delete()
        self.assertEqual(self.availability().data['codigo'], 'COBERTURA_NO_CONFIGURADA')
        ConfiguracionServicio.objects.filter(sede=self.branch).delete()
        self.assertTrue(self.availability(latitud_entrega=None, longitud_entrega=None).data['disponible'])

    def test_operador_mostrador_no_exige_cobertura_pero_si_capacidad(self):
        self.client.force_authenticate(self.operator)
        payload = {**self.data, 'cliente': self.customer.pk, 'modalidad': 'mostrador', 'latitud_entrega': None, 'longitud_entrega': None}
        response = self.client.post('/api/management/orders/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(UbicacionEntrega.objects.exists())
        ConfiguracionServicio.objects.filter(sede=self.branch).update(max_pedidos_activos=1)
        self.assertEqual(self.client.post('/api/management/orders/', payload, format='json').status_code, 409)

    def test_endpoint_autenticado_y_sede_invalida(self):
        self.assertEqual(self.availability(sede=999999).status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.availability().status_code, 401)

    def test_tablas_aditivas_tienen_rls(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT relrowsecurity FROM pg_class WHERE relname IN ('servicio_configuracion', 'servicio_zona_cobertura', 'servicio_ubicacion_entrega')")
            self.assertEqual(cursor.fetchall(), [(True,), (True,), (True,)])


class ConcurrenciaCapacidadTests(TransactionTestCase):
    def test_dos_clientes_compiten_por_el_ultimo_cupo(self):
        prepare(self)
        ConfiguracionServicio.objects.filter(sede=self.branch).update(max_pedidos_activos=1)
        barrier = Barrier(2)

        def confirm():
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(self.user)
                barrier.wait(timeout=10)
                response = client.post('/api/orders/', self.data, format='json')
                return response.status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: confirm(), range(2)))
        self.assertEqual(sorted(responses), [201, 409])
        self.assertEqual(Pedido.objects.filter(sede=self.branch).count(), 1)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.cantidad_disponible, 18)
