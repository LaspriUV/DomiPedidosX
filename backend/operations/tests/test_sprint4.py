import json
from datetime import datetime, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITransactionTestCase

from orders.models import Cliente, DetallePedido, HistorialEstadoPedido, Pedido, Producto, Repartidor
from service_rules.models import ConfiguracionServicio, UbicacionEntrega, ZonaCobertura
from service_rules.tests.fixtures import prepare
from operations.tracking import snapshot, stream_events
from operations.queries import order_queryset, with_details


class Sprint4Tests(APITransactionTestCase):
    def setUp(self):
        prepare(self)
        self.admin = get_user_model().objects.create_superuser('admin4', 'admin4@example.org', 'ClavePrueba-489!')
        self.client.force_authenticate(self.admin)
        self.day = timezone.make_aware(datetime(2026, 12, 3, 12, 0))
        self.courier = Repartidor.objects.create(cedula_repartidor='44', nombre_repartidor='Laura', apellido_repartidor='Pérez',
            telefono_repartidor='3001234567', tipo_vehiculo='Moto', placa_vehiculo='AAA', sede=self.branch)

    def order(self, state='Pendiente', branch=None, customer=None, when=None, point=True, amount=None):
        p = Pedido.objects.create(sede=branch or self.branch, cliente=customer or self.customer, estado_pedido=state,
            direccion_entrega='Calle 1', repartidor=self.courier)
        Pedido.objects.filter(pk=p.pk).update(fecha_hora_pedido=when or self.day)
        p.refresh_from_db()
        DetallePedido.objects.create(pedido=p, producto=self.product, cantidad=2, precio_unitario_aplicado=Decimal('12500.50'), subtotal_linea=amount)
        if point: UbicacionEntrega.objects.create(pedido=p, latitud='3.451600', longitud='-76.532000')
        return p

    def history(self, p, state, minutes):
        return HistorialEstadoPedido.objects.create(pedido=p, estado_anterior='Pendiente', estado_nuevo=state,
            usuario=self.admin, rol_usuario='admin', fecha_hora=p.fecha_hora_pedido + timedelta(minutes=minutes))

    def test_dashboard_cifras_historicas_sin_duplicar_lineas_o_historial(self):
        p = self.order('Entregado', amount=Decimal('19000.00'))
        other_product = Producto.objects.create(nombre_producto='Bebida', codigo_de_barras='s4-bebida', precio_compra=1, precio_venta=2)
        DetallePedido.objects.create(pedido=p, producto=other_product, cantidad=1, precio_unitario_aplicado=Decimal('1000.20'))
        self.history(p, 'Preparando', 5); self.history(p, 'En Camino', 15); self.history(p, 'Entregado', 30)
        self.order('Cancelado'); self.order('Preparando'); self.order('Entregado')
        self.product.precio_venta = 999999; self.product.save()
        data = self.client.get('/api/management/dashboard/?fecha=2026-12-03').data
        self.assertEqual(data['pedidos'], 4)
        self.assertEqual(data['cancelaciones'], 1)
        self.assertEqual(data['ventas'], '45001.20')
        self.assertEqual(data['tiempo_promedio_minutos'], 30)
        self.assertEqual((data['entregados_con_tiempo'], data['entregados_sin_tiempo']), (1, 1))

    def test_dashboard_limites_del_dia_en_colombia_y_sede(self):
        midnight = self.day.replace(hour=0)
        self.order(when=midnight); self.order(when=midnight-timedelta(microseconds=1))
        self.order(when=midnight+timedelta(days=1)-timedelta(microseconds=1))
        self.order(when=midnight+timedelta(days=1)); self.order(branch=self.other)
        data = self.client.get(f'/api/management/dashboard/?fecha=2026-12-03&sede={self.branch.pk}').data
        self.assertEqual(data['pedidos'], 2)
        empty = self.client.get('/api/management/dashboard/?fecha=2020-01-01').data
        self.assertEqual((empty['pedidos'], empty['ventas'], empty['tiempo_promedio_minutos']), (0, '0.00', None))

    def test_ocupacion_distingue_cola_de_reparto_y_capacidad_cero_o_ausente(self):
        for state in ['Pendiente', 'Preparando', 'En Camino', 'Entregado', 'Cancelado']: self.order(state)
        url = f'/api/management/kitchen-occupancy/?sede={self.branch.pk}'
        self.assertIsNone(self.client.get(url).data['porcentaje'])
        ConfiguracionServicio.objects.filter(sede=self.branch).update(capacidad_cocina=1)
        data = self.client.get(url).data
        self.assertEqual((data['en_cocina'], data['pendientes'], data['preparando'], data['porcentaje']), (2, 1, 1, 200))
        ConfiguracionServicio.objects.filter(sede=self.branch).update(capacidad_cocina=0)
        data = self.client.get(url).data
        self.assertTrue(data['saturada']); self.assertIsNone(data['porcentaje'])
        self.assertEqual(self.client.get('/api/management/kitchen-occupancy/').status_code, 400)

    def test_filtros_combinados_incluyen_solo_coincidencias_y_sin_coordenadas_no_tiene_zona(self):
        p = self.order('Entregado'); self.order('Preparando'); self.order('Entregado', branch=self.other)
        self.order('Entregado', point=False); self.order('Entregado', when=self.day-timedelta(days=1))
        zone = ZonaCobertura.objects.get(sede=self.branch)
        url = f'/api/management/search/orders/?desde=2026-12-03&hasta=2026-12-03&sede={self.branch.pk}&estado=Entregado&repartidor={self.courier.pk}&zona={zone.pk}'
        res = self.client.get(url)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r['id_pedido'] for r in res.data['results']], [p.pk])
        self.assertEqual(res.data['results'][0]['zonas'], ['Cali'])
        self.assertEqual(self.client.get(f'/api/management/search/orders/?q=DX-{p.pk:04}').data['count'], 1)

    def test_filtros_invalidos_y_zona_de_otra_sede_no_se_ignoran(self):
        zone = ZonaCobertura.objects.get(sede=self.other)
        for query in ['desde=9999-12-31', 'desde=mal', 'desde=2026-12-04&hasta=2026-12-03', 'estado=Incorrecto', 'pagina=0', 'sede=99999', 'repartidor=0', f'sede={self.branch.pk}&zona={zone.pk}']:
            with self.subTest(query=query): self.assertEqual(self.client.get('/api/management/search/orders/?'+query).status_code, 400)

    def test_paginacion_estable_y_detalle_con_importes(self):
        orders = [self.order() for _ in range(26)]
        first = self.client.get('/api/management/search/orders/').data
        second = self.client.get('/api/management/search/orders/?pagina=2').data
        self.assertEqual((first['count'], len(first['results']), len(second['results'])), (26, 25, 1))
        self.assertEqual(second['results'][0]['id_pedido'], orders[0].pk)
        detail = self.client.get(f'/api/management/search/orders/{orders[0].pk}/').data
        self.assertEqual(detail['total'], '25001.00'); self.assertEqual(len(detail['detalles']), 1)

    def test_busqueda_cliente_nombre_completo_telefono_correo_e_historial_aislado(self):
        self.customer.nombres='Ana'; self.customer.apellidos='Pérez'; self.customer.telefono_cliente='300 123-4567'; self.customer.save()
        p = self.order()
        other = Cliente.objects.create(tipo_documento='CC', numero_documento='222', nombres='Otra', apellidos='Persona', correo_cliente='otra@example.org', fecha_nacimiento='2000-01-01')
        self.order(customer=other)
        for q in ['ana pérez', '3001234567', self.customer.correo_cliente.upper()]:
            res = self.client.get('/api/management/search/customers/', {'q': q}).data
            self.assertEqual([r['id_cliente'] for r in res['results']], [self.customer.pk])
        history = self.client.get(f'/api/management/search/customers/{self.customer.pk}/orders/').data
        self.assertEqual([r['id_pedido'] for r in history['results']], [p.pk])
        data = self.client.get(f'/api/management/search/customers/{self.customer.pk}/').data
        self.assertNotIn('numero_documento', data); self.assertEqual(data['nombre'], 'Ana Pérez')
        self.assertEqual(self.client.get('/api/management/search/customers/?q=inexistente').data['count'], 0)

    def test_solo_admin_accede_a_consultas_aunque_conozca_ids(self):
        p = self.order()
        urls = ['/api/management/dashboard/', f'/api/management/kitchen-occupancy/?sede={self.branch.pk}',
                '/api/management/search/options/', '/api/management/search/orders/', f'/api/management/search/orders/{p.pk}/',
                '/api/management/search/customers/', f'/api/management/search/customers/{self.customer.pk}/',
                f'/api/management/search/customers/{self.customer.pk}/orders/']
        for user in [self.user, self.operator, None]:
            self.client.force_authenticate(user)
            for url in urls:
                with self.subTest(url=url, user=user): self.assertEqual(self.client.get(url).status_code, 401 if user is None else 403)

    def test_seguimiento_solo_del_propietario_sin_exponer_usuarios_del_historial(self):
        p = self.order(); self.history(p, 'Preparando', 2)
        url = f'/api/orders/{p.pk}/tracking/'
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_authenticate(self.user)
        data = self.client.get(url).data
        self.assertEqual(data['pedido']['id_pedido'], p.pk)
        self.assertNotIn('usuario', data['etapas'][1])
        response = self.client.get(url+'events/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'event: snapshot', next(iter(response.streaming_content)))
        response.close()
        self.client.force_authenticate(self.operator)
        self.assertEqual(self.client.get(url+'events/').status_code, 404)

    def test_eta_anclada_no_se_reinicia_y_respeta_la_calculada(self):
        p = self.order()
        first = snapshot(with_details(order_queryset()).get(pk=p.pk))
        with patch('operations.tracking.timezone.now', return_value=timezone.now()+timedelta(minutes=10)):
            second = snapshot(with_details(order_queryset()).get(pk=p.pk))
        self.assertEqual(first['eta'], second['eta'])
        self.assertEqual(first['revision'], second['revision'])
        p.tiempo_estimado_entrega = self.day+timedelta(minutes=90); p.save()
        third = snapshot(with_details(order_queryset()).get(pk=p.pk))
        self.assertEqual(third['eta'], p.tiempo_estimado_entrega); self.assertEqual(third['origen_eta'], 'calculada')
        self.assertNotEqual(first['revision'], third['revision'])

    def test_eventos_reflejan_cambio_de_estado_y_finalizan_al_cancelar(self):
        p = self.order()
        with patch('operations.tracking.STREAM_INTERVAL', 0):
            events = stream_events(self.user, p.pk)
            self.assertIn('Pendiente', next(events))
            Pedido.objects.filter(pk=p.pk).update(estado_pedido='Preparando'); self.history(p, 'Preparando', 2)
            preparing = next(events)
            self.assertIn('Preparando', preparing)
            Pedido.objects.filter(pk=p.pk).update(estado_pedido='Cancelado'); self.history(p, 'Cancelado', 3)
            final = json.loads(next(events).split('data: ')[1])
            self.assertTrue(final['finalizado']); self.assertIsNone(final['eta'])
            with self.assertRaises(StopIteration): next(events)

    def test_demo_repetible_conserva_cuentas_stock_y_configuracion(self):
        with patch.dict('os.environ', {'DOMI_DEMO_PASSWORD': 'ClavePrueba-489!'}):
            call_command('seed_sprint4_demo', stdout=StringIO())
            count = Pedido.objects.count()
            config = ConfiguracionServicio.objects.get(sede__nombre_sede='Demo S4 Centro')
            config.capacidad_cocina=12; config.save()
            call_command('seed_sprint4_demo', stdout=StringIO())
            self.assertEqual(Pedido.objects.count(), count)
            config.refresh_from_db(); self.assertEqual(config.capacidad_cocina, 12)
