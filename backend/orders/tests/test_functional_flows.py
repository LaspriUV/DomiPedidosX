"""Pruebas funcionales end-to-end de los flujos principales del backend (HU-H3)."""

from datetime import time, timedelta, datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from orders.models import (
    Categoria,
    Ciudad,
    Departamento,
    Inventario,
    Pedido,
    PerfilTrabajador,
    Producto,
    Promocion,
    Repartidor,
    Sede,
    TopeCapacidadSede,
)

User = get_user_model()


class FunctionalFlowsTests(APITestCase):
    """
    Pruebas funcionales de los flujos principales de DomiPedidosX (HU-H3):
    1. Flujo completo de compra, promoción, cocina, despacho y entrega con correos.
    2. Flujo de cancelación temprana con restauración de inventario y cupos.
    3. Flujo de saturación de capacidad y desvío a sede alternativa.
    """

    def setUp(self):
        self.depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        self.ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=self.depto)

        self.sede_a = Sede.objects.create(
            nombre_sede="Sede Principal",
            barrio_sede="Granada",
            ciudad=self.ciudad,
            direccion="Av 9 # 10-10",
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
)
        self.sede_b = Sede.objects.create(
            nombre_sede="Sede Alterna",
            barrio_sede="San Fernando",
            ciudad=self.ciudad,
            direccion="Calle 5 # 30-15",
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
)

        self.cat_a = Categoria.objects.create(
            nombre="Pizzas", descripcion="Pizzas al horno", sede=self.sede_a
        )
        self.cat_b = Categoria.objects.create(
            nombre="Pizzas", descripcion="Pizzas al horno", sede=self.sede_b
        )

        self.prod_a = Producto.objects.create(
            codigo_de_barras="FN-001",
            nombre_producto="Pizza Especial",
            tipo_de_producto="Pizzas",
            precio_compra=Decimal("15000.00"),
            precio_venta=Decimal("32000.00"),
            categoria=self.cat_a,
            sede=self.sede_a,
            imagen_url="https://example.com/especial.jpg",
            tiempo_preparacion=20,
        )
        self.prod_b = Producto.objects.create(
            codigo_de_barras="FN-002",
            nombre_producto="Pizza Alterna",
            tipo_de_producto="Pizzas",
            precio_compra=Decimal("15000.00"),
            precio_venta=Decimal("30000.00"),
            categoria=self.cat_b,
            sede=self.sede_b,
            imagen_url="https://example.com/alterna.jpg",
            tiempo_preparacion=15,
        )

        self.inv_a = Inventario.objects.create(
            producto=self.prod_a, sede=self.sede_a, cantidad_disponible=2, stock_minimo=2
        )
        self.inv_b = Inventario.objects.create(
            producto=self.prod_b, sede=self.sede_b, cantidad_disponible=10, stock_minimo=2
        )

        self.admin = User.objects.create_superuser(
            username="admin_fn", email="admin_fn@domi.test", password="Password123!"
        )
        self.operador_a = self._crear_staff(
            "op_a", "op_a@domi.test", PerfilTrabajador.Rol.OPERADOR, self.sede_a
        )
        self.cocina_a = self._crear_staff(
            "coc_a", "coc_a@domi.test", PerfilTrabajador.Rol.COCINA, self.sede_a
        )
        self.rep_user = self._crear_staff(
            "rep_a", "rep_a@domi.test", PerfilTrabajador.Rol.REPARTIDOR, self.sede_a
        )
        self.repartidor = Repartidor.objects.create(
            cedula_repartidor="888777666",
            nombre_repartidor="Diego",
            apellido_repartidor="Salazar",
            telefono_repartidor="3120009988",
            tipo_vehiculo="Moto",
            placa_vehiculo="XYZ999",
            estado_operativo=Repartidor.EstadoOperativo.DISPONIBLE,
            sede=self.sede_a,
            usuario=self.rep_user,
        )

        hoy = timezone.localdate()
        self.promo = Promocion.objects.create(
            nombre="Combo Bienvenida",
            codigo="BIENVENIDO",
            tipo_descuento=Promocion.TipoDescuento.MONTO_FIJO,
            valor_descuento=Decimal("5000.00"),
            sede=self.sede_a,
            fecha_inicio=hoy - timedelta(days=1),
            fecha_fin=hoy + timedelta(days=7),
            cupo_maximo_diario=1,
        )

    def _crear_staff(self, username, email, rol, sede):
        user = User.objects.create_user(
            username=username, email=email, password="Password123!", is_staff=True
        )
        PerfilTrabajador.objects.create(usuario=user, rol=rol, sede=sede)
        return user

    def _registrar_y_autenticar_cliente(self, email="nuevo.cliente@domi.test", doc="99887766"):
        reg = self.client.post(
            "/api/usuarios/",
            {
                "email": email,
                "password": "ClaveFuerte123!",
                "nombres": "Sofía",
                "apellidos": "Castro",
                "tipo_documento": "CC",
                "numero_documento": doc,
                "telefono_cliente": "3187776655",
                "direccion_residencia": "Calle 20 # 5-15",
                "referencia_direccion": "Barrio Versalles",
                "fecha_nacimiento": "1997-08-20",
            },
            format="json",
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED, reg.data)

        login = self.client.post(
            "/api/auth/login/",
            {"username": email, "password": "ClaveFuerte123!"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK, login.data)
        token = login.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return token

    def test_flujo_completo_compra_promocion_cocina_despacho_entrega(self):
        # 1. Registro + Login JWT
        token_cliente = self._registrar_y_autenticar_cliente()

        # 2. Consultar menú y agregar al carrito (HU-C2)
        menu = self.client.get(f"/api/products/?sede={self.sede_a.pk}")
        self.assertEqual(menu.status_code, status.HTTP_200_OK)
        self.assertFalse(menu.data[0]["agotado"])

        c1 = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.prod_a.pk, "cantidad": 1},
            format="json",
        )
        self.assertEqual(c1.status_code, status.HTTP_200_OK)
        c2 = self.client.post(
            "/api/cart/items/",
            {"producto_id": self.prod_a.pk, "cantidad": 1},
            format="json",
        )
        self.assertEqual(c2.status_code, status.HTTP_200_OK)
        self.assertEqual(c2.data["total_unidades"], 2)
        self.assertEqual(c2.data["subtotal"], "64000.00")

        # 3. Confirmar pedido con promoción (HU-B14 + HU-E10)
        order = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_a.pk,
                "direccion_entrega": "Calle 20 # 5-15",
                "notas_cliente": "Sin pimienta",
                "metodo_pago": "efectivo",
                "codigo_promocion": "BIENVENIDO",
                "items": [{"producto_id": self.prod_a.pk, "cantidad": 2}],
            },
            format="json",
        )
        self.assertEqual(order.status_code, status.HTTP_201_CREATED, order.data)
        pedido_id = order.data["id_pedido"]
        self.assertEqual(order.data["promocion_aplicada"]["descuento_aplicado"], "5000.00")

        # Stock quedó en 0 -> alerta de agotado en panel del operador
        self.inv_a.refresh_from_db()
        self.assertEqual(self.inv_a.cantidad_disponible, 0)

        # 4. Cocina consulta cola y pasa a Preparando -> correo HU-G2
        self.client.credentials()
        self.client.force_authenticate(user=self.cocina_a)
        cola = self.client.get("/api/pedidos/cocina/")
        self.assertEqual(len(cola.data["pedidos_por_estado"]["recibidos"]), 1)

        with self.captureOnCommitCallbacks(execute=True):
            prep = self.client.patch(
                f"/api/pedidos/{pedido_id}/estado/",
                {"estado": Pedido.Estado.PREPARANDO},
                format="json",
            )
        self.assertEqual(prep.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("en preparación", mail.outbox[0].subject.lower())

        # 5. Cliente intenta cancelar en preparación -> bloqueado (HU-C7)
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_cliente}")
        cancel_fail = self.client.post(f"/api/orders/{pedido_id}/cancel/")
        self.assertEqual(cancel_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # 6. Cocina despacha (En Camino) y operador asigna repartidor -> HU-G4
        self.client.credentials()
        self.client.force_authenticate(user=self.cocina_a)
        with self.captureOnCommitCallbacks(execute=True):
            en_camino = self.client.patch(
                f"/api/pedidos/{pedido_id}/estado/",
                {"estado": Pedido.Estado.EN_CAMINO},
                format="json",
            )
        self.assertEqual(en_camino.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.operador_a)
        asign = self.client.post(
            f"/api/pedidos/{pedido_id}/asignar/",
            {"modo": "automatico"},
            format="json",
        )
        self.assertEqual(asign.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)  # Correo al repartidor (HU-G4)
        self.assertEqual(mail.outbox[1].to, [self.rep_user.email])

        # 7. Repartidor ve su pedido asignado y marca Entregado -> correo HU-G2
        self.client.force_authenticate(user=self.rep_user)
        mis_entregas = self.client.get("/api/repartidor/pedidos/")
        self.assertEqual(mis_entregas.status_code, status.HTTP_200_OK)
        self.assertEqual(mis_entregas.data[0]["barrio"], "Barrio Versalles")
        self.assertEqual(mis_entregas.data[0]["telefono_cliente"], "3187776655")

        with self.captureOnCommitCallbacks(execute=True):
            ent = self.client.patch(
                f"/api/pedidos/{pedido_id}/estado/",
                {"estado": Pedido.Estado.ENTREGADO},
                format="json",
            )
        self.assertEqual(ent.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 3)  # Correo entrega cliente (HU-G2)
        self.assertIn("entregado", mail.outbox[2].subject.lower())

    def test_flujo_cancelacion_restaura_inventario_y_cupo_promocion(self):
        self._registrar_y_autenticar_cliente("cancel@domi.test", "55443322")

        # Consume las 2 unidades (stock=0) y el único cupo diario de promoción
        r1 = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_a.pk,
                "direccion_entrega": "Calle 20 # 5-15",
                "codigo_promocion": "BIENVENIDO",
                "items": [{"producto_id": self.prod_a.pk, "cantidad": 2}],
            },
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)
        pedido_id = r1.data["id_pedido"]

        # Producto agotado y promo agotada
        r_bloqueado = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_a.pk,
                "direccion_entrega": "Calle 20 # 5-15",
                "codigo_promocion": "BIENVENIDO",
                "items": [{"producto_id": self.prod_a.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(r_bloqueado.status_code, status.HTTP_400_BAD_REQUEST)

        # Cancela en Pendiente -> restaura stock y libera cupo de promoción
        r_cancel = self.client.post(f"/api/orders/{pedido_id}/cancel/")
        self.assertEqual(r_cancel.status_code, status.HTTP_200_OK)

        r_nuevo = self.client.post(
            "/api/orders/",
            {
                "sede": self.sede_a.pk,
                "direccion_entrega": "Calle 20 # 5-15",
                "codigo_promocion": "BIENVENIDO",
                "items": [{"producto_id": self.prod_a.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(r_nuevo.status_code, status.HTTP_201_CREATED)

    def test_flujo_saturacion_capacidad_y_desvio_a_sede_alternativa(self):
        # Admin configura tope de 1 pedido en Sede A
        self.client.force_authenticate(user=self.admin)
        self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_a.pk,
                "nombre_franja": "Hora Pico",
                "hora_inicio": "00:00:00",
                "hora_fin": "23:55:00",
                "max_pedidos_simultaneos": 1,
            },
            format="json",
        )
        self.client.force_authenticate(user=None)
        self._registrar_y_autenticar_cliente("cap@domi.test", "11223344")

        fecha_prueba = timezone.make_aware(datetime(2026, 12, 3, 12, 30))

        with patch("django.utils.timezone.localtime", return_value=fecha_prueba):
            # Primer pedido llena Sede A
            p1 = self.client.post(
                "/api/orders/",
                {
                    "sede": self.sede_a.pk,
                    "direccion_entrega": "Calle 20 # 5-15",
                    "items": [{"producto_id": self.prod_a.pk, "cantidad": 1}],
                },
                format="json",
            )
            self.assertEqual(p1.status_code, status.HTTP_201_CREATED)

            # Segundo pedido en Sede A -> bloqueado con sugerencia de Sede B
            p2 = self.client.post(
                "/api/orders/",
                {
                    "sede": self.sede_a.pk,
                    "direccion_entrega": "Calle 20 # 5-15",
                    "items": [{"producto_id": self.prod_a.pk, "cantidad": 1}],
                },
                format="json",
            )
            self.assertEqual(p2.status_code, status.HTTP_400_BAD_REQUEST)
            sede_sugerida_id = p2.data["alternativas"]["sedes_alternativas"][0]["id_sede"]
            self.assertEqual(sede_sugerida_id, self.sede_b.pk)

            # Cliente acepta sede alternativa -> pedido exitoso
            p3 = self.client.post(
                "/api/orders/",
                {
                    "sede": sede_sugerida_id,
                    "direccion_entrega": "Calle 20 # 5-15",
                    "items": [{"producto_id": self.prod_b.pk, "cantidad": 1}],
                },
                format="json",
            )
            self.assertEqual(p3.status_code, status.HTTP_201_CREATED)
            
    def test_flujo_operador_gestion_sede_catalogo_y_pedido_mostrador(self):
        # 1. Admin registra un nuevo trabajador (HU-A9) y actualiza horario de sede (HU-E8)
        self.client.force_authenticate(user=self.admin)
        nuevo_worker = self.client.post(
            "/api/team-members/",
            {
                "username": "nuevo_op_fn",
                "email": "nuevo_op_fn@domi.test",
                "first_name": "Carlos",
                "last_name": "Vega",
                "password": "Password123!",
                "rol": "operador_sede",
                "sede_id": self.sede_a.pk,
                "telefono": "3112223344",
            },
            format="json",
        )
        self.assertEqual(nuevo_worker.status_code, status.HTTP_201_CREATED)
        self.assertEqual(self.client.get("/api/team-members/").status_code, status.HTTP_200_OK)

        horario = self.client.patch(
            f"/api/branches/{self.sede_a.pk}/horario/",
            {"horario_atencion_apertura": "00:00:00", "horario_atencion_cierre": "23:59:00"},
            format="json",
        )
        self.assertEqual(horario.status_code, status.HTTP_200_OK)

        # 2. Cliente registrado consulta su perfil /me/ y lista de pedidos
        self.client.force_authenticate(user=None)
        token = self._registrar_y_autenticar_cliente("mostrador@domi.test", "77665544")
        me = self.client.get("/api/me/")
        self.assertEqual(me.status_code, status.HTTP_200_OK)

        # Carrito: agregar, quitar ítem y vaciar
        self.client.post("/api/cart/items/", {"producto_id": self.prod_a.pk, "cantidad": 1}, format="json")
        self.assertEqual(self.client.get("/api/cart/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/cart/items/{self.prod_a.pk}/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete("/api/cart/").status_code, status.HTTP_200_OK)

        # 3. Operador crea categoría, producto y toma pedido en mostrador (HU-C11)
        self.client.credentials()
        self.client.force_authenticate(user=self.operador_a)
        cat_resp = self.client.post(
            "/api/management/categories/",
            {"nombre": "Bebidas Fn", "descripcion": "Bebidas frías", "sede": self.sede_a.pk},
            format="json",
        )
        self.assertEqual(cat_resp.status_code, status.HTTP_201_CREATED)

        prod_resp = self.client.post(
            "/api/management/products/",
            {
                "codigo_de_barras": "FN-BEB-1",
                "nombre_producto": "Limonada Fn",
                "categoria": cat_resp.data["id"],
                "sede": self.sede_a.pk,
                "precio_venta": "8000.00",
                "precio_compra": "3000.00",
                "imagen_url": "https://example.com/limonada.jpg",
                "tiempo_preparacion": 3,
            },
            format="json",
        )
        self.assertEqual(prod_resp.status_code, status.HTTP_201_CREATED)

        from orders.models import Cliente
        cliente = Cliente.objects.get(correo_cliente="mostrador@domi.test")
        op_order = self.client.post(
            "/api/management/orders/",
            {
                "sede": self.sede_a.pk,
                "cliente": cliente.pk,
                "modalidad": "mostrador",
                "metodo_pago": "efectivo",
                "items": [{"producto_id": self.prod_a.pk, "cantidad": 1}],
            },
            format="json",
        )
        self.assertEqual(op_order.status_code, status.HTTP_201_CREATED, op_order.data)
        self.assertEqual(self.client.get("/api/management/orders/").status_code, status.HTTP_200_OK)

        # Cliente consulta su pedido creado por el operador
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        mis_pedidos = self.client.get("/api/orders/")
        self.assertEqual(mis_pedidos.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mis_pedidos.data), 1)
        detalle = self.client.get(f"/api/orders/{op_order.data['id_pedido']}/")
        self.assertEqual(detalle.status_code, status.HTTP_200_OK)
        estado = self.client.get(f"/api/orders/{op_order.data['id_pedido']}/status/")
        self.assertEqual(estado.status_code, status.HTTP_200_OK)
