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
    CredencialCliente,
    Departamento,
    Inventario,
    Pedido,
    PerfilTrabajador,
    Producto,
    Promocion,
    Sede,
    UsoPromocion,
)

User = get_user_model()


class PromocionesYCombosHuB16Tests(TestCase):
    def setUp(self):
        depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=depto)
        self.sede_norte = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=ciudad,
            direccion="Av 9N # 15-20",
            activa=True,
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )
        self.sede_sur = Sede.objects.create(
            nombre_sede="Sede Sur",
            barrio_sede="Pance",
            ciudad=ciudad,
            direccion="Calle 18 # 122-10",
            activa=True,
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )

        self.operador = User.objects.create_user(
            username="op_norte",
            email="op@domipedidosx.com",
            password="Password123!",
            is_staff=True,
        )
        PerfilTrabajador.objects.create(
            usuario=self.operador,
            rol=PerfilTrabajador.Rol.OPERADOR,
            sede=self.sede_norte,
        )

        self.user_cliente = User.objects.create_user(
            username="cliente_promo",
            email="cliente.promo@example.com",
            password="Password123!",
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="1144998877",
            nombres="Carlos",
            apellidos="Ruiz",
            telefono_cliente="3110000000",
            correo_cliente="cliente.promo@example.com",
            direccion_residencia="Calle 5 # 10-20",
            fecha_nacimiento=date(1995, 3, 15),
        )
        CredencialCliente.objects.create(cliente=self.cliente, usuario=self.user_cliente)

        cat = Categoria.objects.create(
            nombre="Hamburguesas", sede=self.sede_norte, activo=True
        )
        self.hamburguesa = Producto.objects.create(
            codigo_de_barras="770000000001",
            nombre_producto="Hamburguesa Clásica",
            tipo_de_producto="Hamburguesas",
            categoria=cat,
            sede=self.sede_norte,
            activo=True,
            precio_compra=Decimal("9000.00"),
            precio_venta=Decimal("20000.00"),
        )
        self.bebida = Producto.objects.create(
            codigo_de_barras="770000000002",
            nombre_producto="Limonada Natural",
            tipo_de_producto="Hamburguesas",
            categoria=cat,
            sede=self.sede_norte,
            activo=True,
            precio_compra=Decimal("2000.00"),
            precio_venta=Decimal("6000.00"),
        )
        Inventario.objects.create(
            producto=self.hamburguesa, sede=self.sede_norte, cantidad_disponible=50
        )
        Inventario.objects.create(
            producto=self.bebida, sede=self.sede_norte, cantidad_disponible=50
        )

    def test_operador_crea_y_edita_combo_con_vigencia_y_cupo_diario(self):
        client = APIClient()
        client.force_authenticate(user=self.operador)
        hoy = timezone.localdate()

        payload = {
            "nombre": "Combo Pareja",
            "codigo": "combopareja",
            "descripcion": "2 Hamburguesas + 2 Limonadas",
            "tipo_estrategia": "combo",
            "tipo_descuento": "precio_combo",
            "valor_descuento": "42000.00",
            "fecha_inicio": str(hoy),
            "fecha_fin": str(hoy + timedelta(days=5)),
            "cupo_maximo_diario": 10,
            "productos_combo": [
                {"producto_id": self.hamburguesa.id_producto, "cantidad": 2},
                {"producto_id": self.bebida.id_producto, "cantidad": 2},
            ],
        }
        res = client.post("/api/management/promotions/", payload, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["codigo"], "COMBOPAREJA")
        self.assertEqual(res.data["sede"], self.sede_norte.id_sede)
        self.assertEqual(res.data["precio_regular_combo"], "52000.00")

        promo_id = res.data["id"]
        patch_res = client.patch(
            f"/api/management/promotions/{promo_id}/",
            {"cupo_maximo_diario": 15, "valor_descuento": "40000.00"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data["cupo_maximo_diario"], 15)
        self.assertEqual(patch_res.data["valor_descuento"], "40000.00")

    def test_menu_muestra_solo_promociones_y_combos_vigentes_con_cupo(self):
        hoy = timezone.localdate()
        vigente = Promocion.objects.create(
            nombre="Promo Activa",
            codigo="ACTIVA10",
            tipo_estrategia="promocion",
            tipo_descuento="porcentaje",
            valor_descuento=Decimal("10.00"),
            sede=self.sede_norte,
            fecha_inicio=hoy,
            fecha_fin=hoy + timedelta(days=2),
            cupo_maximo_diario=5,
            activo=True,
        )
        Promocion.objects.create(
            nombre="Promo Vencida",
            codigo="VENCIDA20",
            tipo_estrategia="promocion",
            tipo_descuento="porcentaje",
            valor_descuento=Decimal("20.00"),
            sede=self.sede_norte,
            fecha_inicio=hoy - timedelta(days=5),
            fecha_fin=hoy - timedelta(days=1),
            cupo_maximo_diario=5,
            activo=True,
        )
        sin_cupo = Promocion.objects.create(
            nombre="Promo Agotada Hoy",
            codigo="SINCUPOS",
            tipo_estrategia="promocion",
            tipo_descuento="monto_fijo",
            valor_descuento=Decimal("5000.00"),
            sede=self.sede_norte,
            fecha_inicio=hoy,
            fecha_fin=hoy + timedelta(days=2),
            cupo_maximo_diario=1,
            activo=True,
        )
        pedido_previo = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede_norte,
            direccion_entrega="Calle 5 # 10-20",
        )
        UsoPromocion.objects.create(
            promocion=sin_cupo,
            pedido=pedido_previo,
            cliente=self.cliente,
            fecha_uso=hoy,
            descuento_aplicado=Decimal("5000.00"),
        )

        client = APIClient()
        res = client.get(f"/api/promotions/?sede={self.sede_norte.id_sede}")
        self.assertEqual(res.status_code, 200)
        codigos = [p["codigo"] for p in res.data]
        self.assertEqual(codigos, [vigente.codigo])

    def test_precio_aplicado_al_pedido_coincide_con_el_combo(self):
        hoy = timezone.localdate()
        combo = Promocion.objects.create(
            nombre="Combo Personal",
            codigo="COMBOPERS",
            tipo_estrategia="combo",
            tipo_descuento="precio_combo",
            valor_descuento=Decimal("21000.00"),
            sede=self.sede_norte,
            fecha_inicio=hoy,
            fecha_fin=hoy + timedelta(days=1),
            cupo_maximo_diario=5,
            activo=True,
        )
        combo.productos_combo.create(producto=self.hamburguesa, cantidad=1)
        combo.productos_combo.create(producto=self.bebida, cantidad=1)

        client = APIClient()
        client.force_authenticate(user=self.user_cliente)
        res = client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.id_sede,
                "direccion_entrega": "Recogida en mostrador",
                "modalidad": "mostrador",
                "codigo_promocion": "COMBOPERS",
                "items": [
                    {"producto_id": self.hamburguesa.id_producto, "cantidad": 1},
                    {"producto_id": self.bebida.id_producto, "cantidad": 1},
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        # Precio regular: 20,000 + 6,000 = 26,000. Precio combo: 21,000 -> Descuento: 5,000.
        uso = UsoPromocion.objects.get(pedido_id=res.data["id_pedido"])
        self.assertEqual(uso.descuento_aplicado, Decimal("5000.00"))