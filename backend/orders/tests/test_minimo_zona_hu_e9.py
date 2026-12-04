from datetime import date, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from orders.models import (
    Categoria,
    Ciudad,
    Cliente,
    CredencialCliente,
    Departamento,
    Inventario,
    Pedido,
    Producto,
    Sede,
)
from service_rules.models import ZonaCobertura

User = get_user_model()


class PedidoMinimoPorZonaHuE9Tests(TestCase):
    def setUp(self):
        depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=depto)
        self.sede = Sede.objects.create(
            nombre_sede="Sede Centro",
            barrio_sede="San Antonio",
            ciudad=ciudad,
            direccion="Carrera 4 # 2-10",
            activa=True,
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )

        self.admin = User.objects.create_user(
            username="admin_zonas",
            email="admin.zonas@domipedidosx.com",
            password="Password123!",
            is_staff=True,
            is_superuser=True,
        )

        self.user_cliente = User.objects.create_user(
            username="cliente_zona",
            email="cliente.zona@example.com",
            password="Password123!",
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="1099887766",
            nombres="Laura",
            apellidos="Méndez",
            telefono_cliente="3120000000",
            correo_cliente="cliente.zona@example.com",
            direccion_residencia="Calle 3 # 5-15",
            fecha_nacimiento=date(1996, 8, 20),
        )
        CredencialCliente.objects.create(cliente=self.cliente, usuario=self.user_cliente)

        cat = Categoria.objects.create(
            nombre="Platos", sede=self.sede, activo=True
        )
        self.producto = Producto.objects.create(
            codigo_de_barras="770999000111",
            nombre_producto="Empanada Valluna",
            tipo_de_producto="Platos",
            categoria=cat,
            sede=self.sede,
            activo=True,
            precio_compra=Decimal("2000.00"),
            precio_venta=Decimal("5000.00"),
        )
        Inventario.objects.create(
            producto=self.producto, sede=self.sede, cantidad_disponible=100
        )

        # Zona con pedido mínimo de $20.000
        self.zona = ZonaCobertura.objects.create(
            sede=self.sede,
            nombre="Zona Oeste",
            latitud=Decimal("3.451600"),
            longitud=Decimal("-76.532000"),
            radio_km=Decimal("5.00"),
            valor_minimo_pedido=Decimal("20000.00"),
            activa=True,
        )

    def test_admin_configura_valor_minimo_en_zona_de_cobertura(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)

        res = client.patch(
            f"/api/coverage/zones/{self.zona.pk}/",
            {"valor_minimo_pedido": "25000.00"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["valor_minimo_pedido"], "25000.00")

        self.zona.refresh_from_db()
        self.assertEqual(self.zona.valor_minimo_pedido, Decimal("25000.00"))

    def test_evita_creacion_pedido_si_no_alcanza_minimo_de_zona(self):
        client = APIClient()
        client.force_authenticate(user=self.user_cliente)

        # 3 unidades x $5.000 = $15.000 (< $20.000 mínimo de Zona Oeste)
        res = client.post(
            "/api/orders/",
            {
                "sede": self.sede.id_sede,
                "direccion_entrega": "Calle 3 # 5-15",
                "latitud_entrega": "3.452000",
                "longitud_entrega": "-76.532500",
                "items": [
                    {"producto_id": self.producto.id_producto, "cantidad": 3},
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["codigo"], "PEDIDO_MINIMO_NO_ALCANZADO")
        self.assertEqual(res.data["valor_minimo_pedido"], "20000.00")
        self.assertEqual(res.data["faltante"], "5000.00")
        self.assertEqual(Pedido.objects.count(), 0)

    def test_permite_creacion_pedido_cuando_alcanza_minimo_de_zona(self):
        client = APIClient()
        client.force_authenticate(user=self.user_cliente)

        # 4 unidades x $5.000 = $20.000 (== $20.000 mínimo de Zona Oeste)
        res = client.post(
            "/api/orders/",
            {
                "sede": self.sede.id_sede,
                "direccion_entrega": "Calle 3 # 5-15",
                "latitud_entrega": "3.452000",
                "longitud_entrega": "-76.532500",
                "items": [
                    {"producto_id": self.producto.id_producto, "cantidad": 4},
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Pedido.objects.count(), 1)