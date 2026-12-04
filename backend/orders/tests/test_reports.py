from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from orders.models import (
    Categoria,
    Ciudad,
    Cliente,
    Departamento,
    DetallePedido,
    Pedido,
    Producto,
    Repartidor,
    Sede,
)

User = get_user_model()


class ReportesYExportacionHuF5F7Tests(TestCase):
    def setUp(self):
        depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=depto)
        self.sede_norte = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=ciudad,
            direccion="Av 9N # 10-20",
            activa=True,
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )
        self.sede_sur = Sede.objects.create(
            nombre_sede="Sede Sur",
            barrio_sede="Pance",
            ciudad=ciudad,
            direccion="Calle 18 # 100-20",
            activa=True,
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )

        self.admin = User.objects.create_user(
            username="admin_reportes",
            email="admin.reportes@domipedidosx.com",
            password="Password123!",
            is_staff=True,
            is_superuser=True,
        )

        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="1144001122",
            nombres="Andrés",
            apellidos="Gómez",
            telefono_cliente="3150000000",
            correo_cliente="andres.rep@example.com",
            direccion_residencia="Calle 10 # 5-20",
            fecha_nacimiento=date(1994, 4, 12),
        )

        self.cat_burgers = Categoria.objects.create(
            nombre="Hamburguesas", sede=self.sede_norte, activo=True
        )
        self.cat_bebidas = Categoria.objects.create(
            nombre="Bebidas", sede=self.sede_norte, activo=True
        )

        self.prod_burger = Producto.objects.create(
            codigo_de_barras="7701110001",
            nombre_producto="Doble Carne",
            tipo_de_producto="Hamburguesas",
            categoria=self.cat_burgers,
            sede=self.sede_norte,
            activo=True,
            precio_compra=Decimal("10000.00"),
            precio_venta=Decimal("22000.00"),
        )
        self.prod_jugo = Producto.objects.create(
            codigo_de_barras="7701110002",
            nombre_producto="Jugo de Mango",
            tipo_de_producto="Bebidas",
            categoria=self.cat_bebidas,
            sede=self.sede_norte,
            activo=True,
            precio_compra=Decimal("2500.00"),
            precio_venta=Decimal("7000.00"),
        )

        self.repartidor = Repartidor.objects.create(
            cedula_repartidor="1100223344",
            nombre_repartidor="Mateo",
            apellido_repartidor="Silva",
            telefono_repartidor="3180000000",
            tipo_vehiculo="Moto",
            placa_vehiculo="XYZ12A",
            estado_operativo=Repartidor.EstadoOperativo.DISPONIBLE,
            sede=self.sede_norte,
        )

        pedido_ok = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede_norte,
            repartidor=self.repartidor,
            estado_pedido=Pedido.Estado.ENTREGADO,
            direccion_entrega="Calle 10 # 5-20",
            tarifa_domicilio=Decimal("4000.00"),
            calificacion_repartidor=5,
        )
        DetallePedido.objects.create(
            pedido=pedido_ok,
            producto=self.prod_burger,
            cantidad=2,
            precio_unitario_aplicado=Decimal("22000.00"),
            subtotal_linea=Decimal("44000.00"),
        )
        DetallePedido.objects.create(
            pedido=pedido_ok,
            producto=self.prod_jugo,
            cantidad=3,
            precio_unitario_aplicado=Decimal("7000.00"),
            subtotal_linea=Decimal("21000.00"),
        )

        # Pedido cancelado: no debe contabilizarse en ventas
        pedido_cancelado = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede_norte,
            estado_pedido=Pedido.Estado.CANCELADO,
            direccion_entrega="Calle 10 # 5-20",
        )
        DetallePedido.objects.create(
            pedido=pedido_cancelado,
            producto=self.prod_burger,
            cantidad=5,
            precio_unitario_aplicado=Decimal("22000.00"),
            subtotal_linea=Decimal("110000.00"),
        )

    def test_reporte_ventas_agrupa_por_producto_categoria_y_filtra_por_sede(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)

        res = client.get(f"/api/management/reports/sales/?sede={self.sede_norte.id_sede}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["resumen"]["total_unidades_vendidas"], 5)
        self.assertEqual(res.data["resumen"]["total_facturado"], "65000.00")
        self.assertEqual(len(res.data["por_producto"]), 2)
        self.assertEqual(len(res.data["por_categoria"]), 2)
        self.assertEqual(res.data["por_producto"][0]["nombre_producto"], "Doble Carne")
        self.assertEqual(res.data["por_producto"][0]["monto_total"], "44000.00")

        # Otra sede sin ventas en el período devuelve consolidado vacío
        res_sur = client.get(f"/api/management/reports/sales/?sede={self.sede_sur.id_sede}")
        self.assertEqual(res_sur.status_code, 200)
        self.assertEqual(res_sur.data["resumen"]["total_facturado"], "0.00")

    def test_exportar_reportes_ventas_y_repartidores_csv_compatible_excel(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)
        hoy = timezone.localdate().isoformat()
        hace_7 = (timezone.localdate() - timedelta(days=7)).isoformat()

        res_ventas = client.get(
            f"/api/management/reports/sales/export/?sede={self.sede_norte.id_sede}"
            f"&fecha_inicio={hace_7}&fecha_fin={hoy}&formato=csv"
        )
        self.assertEqual(res_ventas.status_code, 200)
        self.assertIn("attachment; filename=", res_ventas["Content-Disposition"])
        contenido_ventas = res_ventas.content.decode("utf-8-sig")
        self.assertIn("Doble Carne", contenido_ventas)
        self.assertIn("44000.00", contenido_ventas)

        res_rep = client.get(
            f"/api/management/reports/couriers/export/?sede={self.sede_norte.id_sede}"
            f"&fecha_inicio={hace_7}&fecha_fin={hoy}&formato=csv"
        )
        self.assertEqual(res_rep.status_code, 200)
        self.assertIn("attachment; filename=", res_rep["Content-Disposition"])
        contenido_rep = res_rep.content.decode("utf-8-sig")
        self.assertIn("Mateo Silva", contenido_rep)
        self.assertIn("4000.00", contenido_rep)