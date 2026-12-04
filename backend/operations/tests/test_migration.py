from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class Sprint4MigrationTests(TransactionTestCase):
    def test_ampliar_configuracion_conserva_datos_del_sprint3(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [('service_rules', '0001_initial'), ('orders', '0017_inventario_actualizado_en')]
        try:
            executor.migrate(previous)
            apps = executor.loader.project_state(previous).apps
            department = apps.get_model('orders', 'Departamento').objects.create(nombre_departamento='Migración S4')
            city = apps.get_model('orders', 'Ciudad').objects.create(nombre_ciudad='Migración S4', departamento=department)
            branch = apps.get_model('orders', 'Sede').objects.create(nombre_sede='Previa S4', barrio_sede='Centro', ciudad=city,
                direccion='Casa previa S4', horario_atencion_apertura='00:00', horario_atencion_cierre='23:59')
            config = apps.get_model('service_rules', 'ConfiguracionServicio').objects.create(sede=branch, validar_cobertura=True, max_pedidos_activos=11)
            MigrationExecutor(connection).migrate(latest)
            from service_rules.models import ConfiguracionServicio
            updated = ConfiguracionServicio.objects.get(pk=config.pk)
            self.assertTrue(updated.validar_cobertura)
            self.assertEqual(updated.max_pedidos_activos, 11)
            self.assertIsNone(updated.capacidad_cocina)
            self.assertEqual(updated.minutos_reparto, 15)
            with connection.cursor() as cursor:
                cursor.execute("SELECT relrowsecurity FROM pg_class WHERE relname='servicio_configuracion'")
                self.assertTrue(cursor.fetchone()[0])
        finally:
            MigrationExecutor(connection).migrate(latest)
