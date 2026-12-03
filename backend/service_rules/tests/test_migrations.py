from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class Sprint3MigrationTests(TransactionTestCase):
    def test_actualizar_main_conserva_inventario_y_no_inventa_fechas_o_reglas(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [('orders', '0016_horario_semanal_y_sede_activa'), ('order_entry', '0002_registropedido_cliente_final_and_more'), ('service_rules', None)]
        try:
            executor.migrate(previous)
            apps = executor.loader.project_state([previous[0], previous[1]]).apps
            department = apps.get_model('orders', 'Departamento').objects.create(nombre_departamento='Migración S3')
            city = apps.get_model('orders', 'Ciudad').objects.create(nombre_ciudad='Migración S3', departamento=department)
            branch = apps.get_model('orders', 'Sede').objects.create(nombre_sede='Previa', barrio_sede='Centro', ciudad=city,
                direccion='Casa previa', horario_atencion_apertura='00:00', horario_atencion_cierre='23:59')
            product = apps.get_model('orders', 'Producto').objects.create(codigo_de_barras='previo', nombre_producto='Previo', precio_compra=1, precio_venta=2)
            inv = apps.get_model('orders', 'Inventario').objects.create(sede=branch, producto=product, cantidad_disponible=17, stock_minimo=4, stock_maximo=200)
            MigrationExecutor(connection).migrate(latest)
            from orders.models import Inventario
            from service_rules.models import ConfiguracionServicio
            inventory = Inventario.objects.get(pk=inv.pk)
            self.assertEqual((inventory.cantidad_disponible, inventory.stock_minimo, inventory.stock_maximo), (17, 4, 200))
            self.assertIsNone(inventory.actualizado_en)
            self.assertFalse(ConfiguracionServicio.objects.exists())
        finally:
            MigrationExecutor(connection).migrate(latest)
