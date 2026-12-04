from django.core.management import call_command
from django.test import TestCase

from orders.models import (
    Categoria,
    Ciudad,
    Departamento,
    Inventario,
    Producto,
    Sede,
)


class SeedDemoTests(TestCase):
    def setUp(self):
        ciudad = Ciudad.objects.create(
            nombre_ciudad="Cali Prueba",
            departamento=Departamento.objects.create(nombre_departamento="Valle"),
        )
        self.sede = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=ciudad,
            direccion="Avenida 1 # 2-3",
            horario_atencion_apertura="08:00",
            horario_atencion_cierre="22:00",
        )
        self.categoria_antigua = Categoria.objects.create(
            nombre="Catálogo anterior", sede=self.sede
        )
        self.producto_antiguo = Producto.objects.create(
            codigo_de_barras="OLD-001",
            nombre_producto="Producto anterior",
            tipo_de_producto="Comida",
            precio_compra=1000,
            precio_venta=2000,
            categoria=self.categoria_antigua,
            sede=self.sede,
        )
        self.inventario_antiguo = Inventario.objects.create(
            producto=self.producto_antiguo, sede=self.sede, cantidad_disponible=5
        )

    def test_desactiva_catalogo_anterior_y_carga_menu_en_todas_las_sedes(self):
        call_command("seed_demo", verbosity=0)

        self.categoria_antigua.refresh_from_db()
        self.producto_antiguo.refresh_from_db()
        self.inventario_antiguo.refresh_from_db()
        self.assertFalse(self.categoria_antigua.activo)
        self.assertFalse(self.producto_antiguo.activo)
        self.assertFalse(self.inventario_antiguo.activo)

        sedes = Sede.objects.count()
        self.assertEqual(Producto.objects.filter(activo=True).count(), sedes * 12)
        self.assertEqual(Categoria.objects.filter(activo=True).count(), sedes * 4)
        self.assertEqual(Inventario.objects.filter(activo=True).count(), sedes * 12)
        self.assertTrue(
            Producto.objects.filter(
                sede=self.sede,
                nombre_producto="Hamburguesa clásica",
                categoria__nombre="Hamburguesas",
                activo=True,
            ).exists()
        )

    def test_seed_es_repetible_sin_duplicar_productos(self):
        call_command("seed_demo", verbosity=0)
        cantidad_productos = Producto.objects.count()
        cantidad_categorias = Categoria.objects.count()

        call_command("seed_demo", verbosity=0)

        self.assertEqual(Producto.objects.count(), cantidad_productos)
        self.assertEqual(Categoria.objects.count(), cantidad_categorias)