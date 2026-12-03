from datetime import date, datetime, time
from decimal import Decimal
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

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
    Sede,
)

User = get_user_model()


class Sprint2WilliamTests(APITestCase):
    """
    Pruebas unitarias para las historias del Sprint 2 asignadas a William David:
    - HU-B14: Bloqueo automático de productos agotados y alertas de stock por sede.
    - HU-C2: Actualizar carrito de compras con recálculo automático.
    - HU-C6: Función cancelar pedido (cliente, operador, admin) y salida de cocina.
    - HU-C7: Restringir cancelación cuando el pedido ya está en preparación.
    """

    def setUp(self):
        self.depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        self.ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=self.depto)

        self.sede_norte = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=self.ciudad,
            direccion="Av 9 # 10-20",
            dias_atencion=list(range(7)),
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )
        self.sede_sur = Sede.objects.create(
            nombre_sede="Sede Sur",
            barrio_sede="Ciudad Jardín",
            ciudad=self.ciudad,
            direccion="Cra 100 # 15-30",
            dias_atencion=list(range(7)),
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )

        self.cat_norte = Categoria.objects.create(
            nombre="Pizzas", descripcion="Pizzas artesanales", sede=self.sede_norte
        )
        self.cat_sur = Categoria.objects.create(
            nombre="Bebidas", descripcion="Bebidas frías", sede=self.sede_sur
        )

        self.pizza = Producto.objects.create(
            codigo_de_barras="PIZ-001",
            nombre_producto="Pizza Margarita",
            tipo_de_producto="Pizzas",
            precio_compra=Decimal("12000.00"),
            precio_venta=Decimal("25000.00"),
            categoria=self.cat_norte,
            sede=self.sede_norte,
            imagen_url="https://example.com/pizza.jpg",
            tiempo_preparacion=20,
        )
        self.gaseosa = Producto.objects.create(
            codigo_de_barras="BEB-001",
            nombre_producto="Gaseosa 1.5L",
            tipo_de_producto="Pizzas",
            precio_compra=Decimal("3000.00"),
            precio_venta=Decimal("7000.00"),
            categoria=self.cat_norte,
            sede=self.sede_norte,
            imagen_url="https://example.com/gaseosa.jpg",
            tiempo_preparacion=2,
        )
        self.jugo_sur = Producto.objects.create(
            codigo_de_barras="JUG-001",
            nombre_producto="Jugo Natural",
            tipo_de_producto="Bebidas",
            precio_compra=Decimal("3000.00"),
            precio_venta=Decimal("8000.00"),
            categoria=self.cat_sur,
            sede=self.sede_sur,
            imagen_url="https://example.com/jugo.jpg",
            tiempo_preparacion=5,
        )

        self.inv_pizza = Inventario.objects.create(
            producto=self.pizza,
            sede=self.sede_norte,
            cantidad_disponible=3,
            stock_minimo=5,
        )
        self.inv_gaseosa = Inventario.objects.create(
            producto=self.gaseosa,
            sede=self.sede_norte,
            cantidad_disponible=0,
            stock_minimo=5,
        )
        self.inv_jugo_sur = Inventario.objects.create(
            producto=self.jugo_sur,
            sede=self.sede_sur,
            cantidad_disponible=4,
            stock_minimo=2,
        )

        # Cliente
        self.cliente_user = User.objects.create_user(
            username="cliente@test.com",
            email="cliente@test.com",
            password="ClaveSegura123!",
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="12345678",
            nombres="Laura",
            apellidos="Gómez",
            telefono_cliente="3001112233",
            correo_cliente="cliente@test.com",
            direccion_residencia="Calle 10 # 20-30",
            fecha_nacimiento=date(1998, 5, 10),
        )
        CredencialCliente.objects.create(cliente=self.cliente, usuario=self.cliente_user)

        # Operador Norte, Operador Sur, Cocina Norte y Admin
        self.operador_norte = User.objects.create_user(
            username="op_norte", email="op_norte@test.com", password="Clave123!", is_staff=True
        )
        PerfilTrabajador.objects.create(
            usuario=self.operador_norte, rol="operador_sede", sede=self.sede_norte
        )

        self.operador_sur = User.objects.create_user(
            username="op_sur", email="op_sur@test.com", password="Clave123!", is_staff=True
        )
        PerfilTrabajador.objects.create(
            usuario=self.operador_sur, rol="operador_sede", sede=self.sede_sur
        )

        self.cocina_norte = User.objects.create_user(
            username="cocina_norte", email="cocina@test.com", password="Clave123!", is_staff=True
        )
        PerfilTrabajador.objects.create(
            usuario=self.cocina_norte, rol="cocina", sede=self.sede_norte
        )

        self.admin = User.objects.create_superuser(
            username="admin_s2", email="admin_s2@test.com", password="Clave123!"
        )

    # --- HU-B14 ---
    def test_producto_agotado_se_bloquea_en_pedido_y_carrito(self):
        self.client.force_authenticate(user=self.cliente_user)

        menu_resp = self.client.get(f"/api/products/?sede={self.sede_norte.pk}")
        self.assertEqual(menu_resp.status_code, status.HTTP_200_OK)
        by_id = {item["id_producto"]: item for item in menu_resp.data}
        self.assertTrue(by_id[self.gaseosa.pk]["agotado"])
        self.assertFalse(by_id[self.pizza.pk]["agotado"])

        cart_resp = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.gaseosa.pk, "cantidad": 1},
            format="json",
        )
        self.assertEqual(cart_resp.status_code, status.HTTP_400_BAD_REQUEST)

        order_resp = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.pk,
                "direccion_entrega": "Calle 10 # 20-30",
                "items": [{"producto_id": self.gaseosa.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(order_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pedido_descuenta_stock_y_bloquea_al_llegar_a_cero(self):
        self.client.force_authenticate(user=self.cliente_user)
        resp1 = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.pk,
                "direccion_entrega": "Calle 10 # 20-30",
                "items": [{"producto_id": self.pizza.pk, "cantidad": 3}],
            },
            format="json",
        )
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)

        self.inv_pizza.refresh_from_db()
        self.assertEqual(self.inv_pizza.cantidad_disponible, 0)
        self.assertTrue(self.inv_pizza.esta_agotado)

        resp2 = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.pk,
                "direccion_entrega": "Calle 10 # 20-30",
                "items": [{"producto_id": self.pizza.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_alertas_inventario_corresponden_a_su_sede(self):
        producto_inactivo = Producto.objects.create(
            codigo_de_barras="INACT-001",
            nombre_producto="Producto fuera de inventario",
            tipo_de_producto="Pizzas",
            precio_compra=Decimal("1000.00"),
            precio_venta=Decimal("2000.00"),
            categoria=self.cat_norte,
            sede=self.sede_norte,
            imagen_url="https://example.com/inactivo.jpg",
            tiempo_preparacion=5,
        )
        Inventario.objects.create(
            producto=producto_inactivo,
            sede=self.sede_norte,
            cantidad_disponible=0,
            stock_minimo=5,
            activo=False,
        )
        self.client.force_authenticate(user=self.operador_norte)
        resp = self.client.get("/api/management/inventory/alerts/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        niveles = {item["producto_id"]: item["nivel"] for item in resp.data}
        self.assertEqual(niveles[self.gaseosa.pk], "agotado")
        self.assertEqual(niveles[self.pizza.pk], "stock_bajo")
        self.assertNotIn(producto_inactivo.pk, niveles)
        self.assertNotIn(self.jugo_sur.pk, niveles)

        # Operador sur no ve alertas porque su stock (4) > stock_minimo (2)
        self.client.force_authenticate(user=self.operador_sur)
        resp_sur = self.client.get("/api/management/inventory/alerts/")
        self.assertEqual(resp_sur.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_sur.data, [])

    # --- HU-C2 ---
    def test_agregar_producto_al_carrito_incrementa_y_recalcula_subtotal(self):
        self.client.force_authenticate(user=self.cliente_user)

        r1 = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.pizza.pk, "cantidad": 1},
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r1.data["total_unidades"], 1)
        self.assertEqual(r1.data["subtotal"], "25000.00")

        # Agregar nuevamente el mismo producto incrementa su cantidad (1 + 2 = 3)
        r2 = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.pizza.pk, "cantidad": 2},
            format="json",
        )
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(r2.data["items"]), 1)
        self.assertEqual(r2.data["items"][0]["cantidad"], 3)
        self.assertEqual(r2.data["items"][0]["subtotal_linea"], "75000.00")
        self.assertEqual(r2.data["total_unidades"], 3)
        self.assertEqual(r2.data["subtotal"], "75000.00")
        self.assertEqual(r2.data["total"], "75000.00")

    def test_actualizar_cantidad_y_rechazar_mezcla_de_sedes_en_carrito(self):
        self.client.force_authenticate(user=self.cliente_user)
        self.client.post(
            "/api/cart/items/",
            {"producto_id": self.pizza.pk, "cantidad": 1},
            format="json",
        )

        # No permite mezclar producto de Sede Sur
        r_otra = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.jugo_sur.pk, "cantidad": 1},
            format="json",
        )
        self.assertEqual(r_otra.status_code, status.HTTP_400_BAD_REQUEST)

        # No permite exceder stock disponible (3)
        r_exceso = self.client.patch(
            f"/api/cart/items/{self.pizza.pk}/",
            {"cantidad": 5},
            format="json",
        )
        self.assertEqual(r_exceso.status_code, status.HTTP_400_BAD_REQUEST)

        # Actualizar a cantidad válida recalcula
        r_ok = self.client.patch(
            f"/api/cart/items/{self.pizza.pk}/",
            {"cantidad": 2},
            format="json",
        )
        self.assertEqual(r_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ok.data["subtotal"], "50000.00")

    # --- HU-C6 y HU-C7 ---
    def test_cancelar_pedido_pendiente_sale_de_cocina_y_restaura_stock(self):
        self.client.force_authenticate(user=self.cliente_user)
        order_resp = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.pk,
                "direccion_entrega": "Calle 10 # 20-30",
                "items": [{"producto_id": self.pizza.pk, "cantidad": 2}],
            },
            format="json",
        )
        self.assertEqual(order_resp.status_code, status.HTTP_201_CREATED)
        pedido_id = order_resp.data["id_pedido"]

        self.inv_pizza.refresh_from_db()
        self.assertEqual(self.inv_pizza.cantidad_disponible, 1)

        # Cocina ve el pedido en recibidos antes de cancelar
        self.client.force_authenticate(user=self.cocina_norte)
        cocina_antes = self.client.get("/api/pedidos/cocina/")
        self.assertEqual(len(cocina_antes.data["pedidos_por_estado"]["recibidos"]), 1)

        # Cliente cancela el pedido
        self.client.force_authenticate(user=self.cliente_user)
        cancel_resp = self.client.post(f"/api/orders/{pedido_id}/cancel/")
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_resp.data["estado_pedido"], "Cancelado")

        # Stock restaurado y cocina ya no lo visualiza
        self.inv_pizza.refresh_from_db()
        self.assertEqual(self.inv_pizza.cantidad_disponible, 3)

        self.client.force_authenticate(user=self.cocina_norte)
        cocina_despues = self.client.get("/api/pedidos/cocina/")
        self.assertEqual(len(cocina_despues.data["pedidos_por_estado"]["recibidos"]), 0)

    def test_operador_sede_puede_cancelar_y_otro_operador_no(self):
        pedido = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede_norte,
            direccion_entrega="Calle 10 # 20-30",
            estado_pedido="Pendiente",
        )

        self.client.force_authenticate(user=self.operador_sur)
        r_otro = self.client.post(f"/api/orders/{pedido.pk}/cancel/")
        self.assertEqual(r_otro.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.operador_norte)
        r_ok = self.client.post(f"/api/orders/{pedido.pk}/cancel/")
        self.assertEqual(r_ok.status_code, status.HTTP_200_OK)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado_pedido, "Cancelado")

    def test_restringe_cancelacion_cuando_esta_en_preparacion_o_posterior(self):
        for estado in ["Preparando", "En Camino", "Entregado"]:
            pedido = Pedido.objects.create(
                cliente=self.cliente,
                sede=self.sede_norte,
                direccion_entrega="Calle 10 # 20-30",
                estado_pedido=estado,
            )
            self.client.force_authenticate(user=self.cliente_user)
            resp = self.client.post(f"/api/orders/{pedido.pk}/cancel/")
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("error", resp.data)
            pedido.refresh_from_db()
            self.assertEqual(pedido.estado_pedido, estado)

    def test_horario_nocturno_configurable_y_limitado_a_sede_del_operador(self):
        self.client.force_authenticate(user=self.operador_norte)
        horario = self.client.patch(
            f"/api/branches/{self.sede_norte.pk}/horario/",
            {
                "activa": False,
                "dias_atencion": [2, 3, 4, 5, 6],
                "horario_atencion_apertura": "16:00",
                "horario_atencion_cierre": "01:00",
            },
            format="json",
        )
        self.assertEqual(horario.status_code, status.HTTP_200_OK)
        self.assertFalse(horario.data["activa"])
        self.assertEqual(horario.data["dias_atencion"], [2, 3, 4, 5, 6])
        self.assertEqual(horario.data["horario_atencion_apertura"], "16:00:00")
        self.assertEqual(horario.data["horario_atencion_cierre"], "01:00:00")

        dias_invalidos = self.client.patch(
            f"/api/branches/{self.sede_norte.pk}/horario/",
            {"dias_atencion": []},
            format="json",
        )
        self.assertEqual(dias_invalidos.status_code, status.HTTP_400_BAD_REQUEST)

        otra_sede = self.client.patch(
            f"/api/branches/{self.sede_sur.pk}/horario/",
            {
                "horario_atencion_apertura": "16:00",
                "horario_atencion_cierre": "01:00",
            },
            format="json",
        )
        self.assertEqual(otra_sede.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.admin)
        horario_ambiguo = self.client.patch(
            f"/api/branches/{self.sede_norte.pk}/horario/",
            {
                "horario_atencion_apertura": "16:00",
                "horario_atencion_cierre": "16:00",
            },
            format="json",
        )
        self.assertEqual(horario_ambiguo.status_code, status.HTTP_400_BAD_REQUEST)

    def test_horario_que_cruza_medianoche_y_bloqueo_de_pedidos_fuera_de_horario(self):
        self.sede_norte.horario_atencion_apertura = time(16, 0)
        self.sede_norte.horario_atencion_cierre = time(1, 0)
        self.sede_norte.save()
        self.assertTrue(self.sede_norte.esta_en_horario(time(20, 0)))
        self.assertTrue(self.sede_norte.esta_en_horario(time(0, 30)))
        self.assertFalse(self.sede_norte.esta_en_horario(time(1, 0)))
        self.assertFalse(self.sede_norte.esta_en_horario(time(15, 59)))

        self.sede_norte.horario_atencion_apertura = time(12, 0)
        self.sede_norte.horario_atencion_cierre = time(12, 0)
        self.sede_norte.save()
        self.client.force_authenticate(user=self.cliente_user)

        carrito = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.pizza.pk, "cantidad": 1},
            format="json",
        )
        self.assertEqual(carrito.status_code, status.HTTP_400_BAD_REQUEST)

        pedido = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.pk,
                "direccion_entrega": "Calle 10 # 20-30",
                "items": [{"producto_id": self.pizza.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(pedido.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dias_y_estado_de_sede_controlan_apertura_y_acceso_publico(self):
        self.sede_norte.dias_atencion = [2]
        self.sede_norte.save(update_fields=["dias_atencion"])
        self.assertTrue(self.sede_norte.esta_en_horario(datetime(2026, 6, 3, 20, 0)))
        self.assertFalse(self.sede_norte.esta_en_horario(datetime(2026, 6, 2, 20, 0)))

        self.sede_norte.activa = False
        self.sede_norte.save(update_fields=["activa"])
        self.assertFalse(self.sede_norte.esta_en_horario(datetime(2026, 6, 3, 20, 0)))

        self.client.force_authenticate(user=self.operador_norte)
        gestion = self.client.get("/api/management/branches/")
        self.assertEqual(gestion.status_code, status.HTTP_200_OK)
        self.assertIn(self.sede_norte.pk, [sede["id_sede"] for sede in gestion.data])
        self.assertNotIn(
            self.sede_norte.pk,
            [sede["id_sede"] for sede in self.client.get("/api/branches/").data],
        )
        self.assertEqual(
            self.client.get(f"/api/products/?sede={self.sede_norte.pk}").data,
            [],
        )

        self.client.force_authenticate(user=self.cliente_user)
        pedido = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_norte.pk,
                "direccion_entrega": "Calle 10 # 20-30",
                "items": [{"producto_id": self.pizza.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(pedido.status_code, status.HTTP_400_BAD_REQUEST)
