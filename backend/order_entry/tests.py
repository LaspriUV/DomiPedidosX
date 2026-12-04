from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from order_entry.models import CLIENTE_FINAL_CORREO
from orders.models import (
    Ciudad, Cliente, CredencialCliente, Departamento, Pedido, PerfilPersonal, Producto, Sede,
)

from .models import RegistroPedido


class PedidoEntradaTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        ciudad = Ciudad.objects.create(
            nombre_ciudad="Cali", departamento=Departamento.objects.create(nombre_departamento="Valle")
        )
        sede = dict(ciudad=ciudad, barrio_sede="Centro", horario_atencion_apertura="00:00",
                    horario_atencion_cierre="23:59", dias_atencion=list(range(7)))
        cls.sede = Sede.objects.create(nombre_sede="Centro", direccion="Calle 1", **sede)
        cls.otra_sede = Sede.objects.create(nombre_sede="Norte", direccion="Calle 2", **sede)
        cls.operador = user.objects.create_user("operador", is_staff=True)
        PerfilPersonal.objects.create(usuario=cls.operador, rol="operator", sede=cls.sede)
        cls.admin = user.objects.create_superuser(
            "administrador", email="admin@example.com", password="AdminPassword123!"
        )
        cls.cocina = user.objects.create_user("cocina", is_staff=True)
        PerfilPersonal.objects.create(usuario=cls.cocina, rol="kitchen", sede=cls.sede)
        cls.titular = user.objects.create_user("ana")
        cls.otro = user.objects.create_user("luis")
        for usuario in (cls.titular, cls.otro):
            cliente = Cliente.objects.create(
                tipo_documento="CC", numero_documento=str(usuario.pk), nombres=usuario.username,
                apellidos="Prueba", correo_cliente=f"{usuario.username}@example.com",
                direccion_residencia="Casa 5", fecha_nacimiento="2000-01-01",
            )
            CredencialCliente.objects.create(usuario=usuario, cliente=cliente)
        cls.cliente = cls.titular.cliente_credencial.cliente
        cls.producto = Producto.objects.create(
            sede=cls.sede, codigo_de_barras="123", nombre_producto="Pizza", tipo_de_producto="Comida",
            precio_compra=5000, precio_venta=Decimal("10550.50"),
        )

    def datos(self, **cambios):
        return dict({
            "cliente": self.cliente.pk, "sede": self.sede.pk, "modalidad": "domicilio",
            "metodo_pago": "efectivo", "direccion_entrega": "Casa 5",
            "items": [{"producto_id": self.producto.pk, "cantidad": 2}],
        }, **cambios)

    def crear_operador(self, **cambios):
        self.client.force_authenticate(self.operador)
        return self.client.post("/api/management/orders/", self.datos(**cambios), format="json")

    def test_pedido_de_mostrador_persiste_cliente_creador_real_y_precio_del_catalogo(self):
        response = self.crear_operador(
            modalidad="mostrador", operador_creador=self.cocina.pk, metodo_pago="tarjeta",
            items=[{"producto_id": self.producto.pk, "cantidad": 2, "precio_venta": 1}],
        )
        self.assertEqual(response.status_code, 201, response.data)
        pedido = Pedido.objects.get(pk=response.data["id_pedido"])
        self.assertEqual(pedido.cliente, self.cliente)
        self.assertEqual(pedido.sede, self.sede)
        self.assertEqual(pedido.direccion_entrega, "")
        self.assertEqual(pedido.estado_pedido, Pedido.Estado.PENDIENTE)
        self.assertEqual(pedido.registro_entrada.operador_creador, self.operador)
        self.assertEqual(pedido.registro_entrada.metodo_pago, "tarjeta")
        self.assertEqual(pedido.registro_entrada.modalidad, "mostrador")
        self.assertFalse(response.data["cliente_final"])
        self.assertEqual(pedido.detalles.get().precio_unitario_aplicado, self.producto.precio_venta)
        self.client.force_authenticate(self.titular)
        detail = self.client.get(f"/api/orders/{pedido.pk}/")
        self.assertEqual(detail.data["detalles"][0]["nombre_producto"], self.producto.nombre_producto)
        self.assertEqual(detail.data["operador_creador"], self.operador.pk)

    def test_cliente_final_guarda_contacto_sin_crear_credencial_y_no_aparece_como_registrado(self):
        datos = self.datos()
        datos.pop("cliente")
        datos.update(
            cliente_final=True,
            contacto_nombre="Carlos Pérez",
            contacto_telefono="3001234567",
        )
        self.client.force_authenticate(self.operador)
        response = self.client.post("/api/management/orders/", datos, format="json")

        self.assertEqual(response.status_code, 201, response.data)
        pedido = Pedido.objects.get(pk=response.data["id_pedido"])
        cliente_final = Cliente.objects.get(correo_cliente=CLIENTE_FINAL_CORREO)
        self.assertEqual(pedido.cliente, cliente_final)
        self.assertFalse(CredencialCliente.objects.filter(cliente=cliente_final).exists())
        self.assertTrue(pedido.registro_entrada.cliente_final)
        self.assertEqual(pedido.registro_entrada.contacto_nombre, "Carlos Pérez")
        self.assertEqual(pedido.registro_entrada.contacto_telefono, "3001234567")
        self.assertEqual(response.data["cliente_nombre"], "Carlos Pérez")
        self.assertEqual(response.data["telefono_cliente"], "3001234567")

        clientes = self.client.get("/api/customers/")
        self.assertEqual(clientes.status_code, 200)
        self.assertNotIn(cliente_final.pk, [cliente["id"] for cliente in clientes.data])

    def test_operador_solo_su_sede_y_solo_rol_operador(self):
        self.assertEqual(self.crear_operador(sede=self.otra_sede.pk).status_code, 403)
        for usuario in (self.cocina, self.titular, None):
            self.client.force_authenticate(usuario)
            respuesta = self.client.post("/api/management/orders/", self.datos(), format="json")
            self.assertEqual(respuesta.status_code, 403 if usuario else 401)
        self.assertFalse(Pedido.objects.exists())

    def test_operador_lista_solo_pedidos_activos_de_su_sede(self):
        pedido_activo = self.crear_operador().data["id_pedido"]
        Pedido.objects.create(
            cliente=self.cliente,
            sede=self.otra_sede,
            direccion_entrega="Otra sede",
        )
        pedido_cancelado = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede,
            direccion_entrega="Pedido terminado",
            estado_pedido=Pedido.Estado.CANCELADO,
        )
        pedido_entregado = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede,
            direccion_entrega="Pedido entregado",
            estado_pedido=Pedido.Estado.ENTREGADO,
        )

        self.client.force_authenticate(self.operador)
        respuesta = self.client.get("/api/management/orders/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([pedido["id_pedido"] for pedido in respuesta.data], [pedido_activo])
        self.assertEqual(respuesta.data[0]["cliente_nombre"], "ana Prueba")
        self.assertEqual(respuesta.data[0]["sede_nombre"], "Centro")

        todos = self.client.get("/api/management/orders/?todos=true")
        self.assertEqual(todos.status_code, 200)
        self.assertEqual(
            {pedido["id_pedido"] for pedido in todos.data},
            {pedido_activo, pedido_cancelado.pk, pedido_entregado.pk},
        )

        self.client.force_authenticate(self.cocina)
        self.assertEqual(self.client.get("/api/management/orders/").status_code, 403)

    def test_administrador_lista_pedidos_activos_todas_las_sedes_o_filtrados(self):
        pedido_centro = Pedido.objects.create(
            cliente=self.cliente, sede=self.sede, direccion_entrega="Casa Centro"
        )
        pedido_norte = Pedido.objects.create(
            cliente=self.cliente, sede=self.otra_sede, direccion_entrega="Casa Norte"
        )
        pedido_cancelado = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.otra_sede,
            direccion_entrega="Pedido cancelado",
            estado_pedido=Pedido.Estado.CANCELADO,
        )
        self.client.force_authenticate(self.admin)

        activos = self.client.get("/api/management/orders/")
        self.assertEqual(activos.status_code, 200)
        self.assertEqual(
            {pedido["id_pedido"] for pedido in activos.data},
            {pedido_centro.pk, pedido_norte.pk},
        )

        sede_filtrada = self.client.get(
            f"/api/management/orders/?sede={self.otra_sede.pk}"
        )
        self.assertEqual(sede_filtrada.status_code, 200)
        self.assertEqual(
            {pedido["id_pedido"] for pedido in sede_filtrada.data},
            {pedido_norte.pk},
        )

        historial = self.client.get(
            f"/api/management/orders/?todos=true&sede={self.otra_sede.pk}"
        )
        self.assertEqual(historial.status_code, 200)
        self.assertEqual(
            {pedido["id_pedido"] for pedido in historial.data},
            {pedido_norte.pk, pedido_cancelado.pk},
        )
        self.assertEqual(
            self.client.get("/api/management/orders/?sede=desconocida").status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/management/orders/", self.datos(), format="json"
            ).status_code,
            403,
        )

    def test_validacion_no_deja_pedidos_parciales(self):
        for cambios in (
            {"direccion_entrega": " "}, {"metodo_pago": "otro"}, {"cliente": 99999},
            {"items": []}, {"items": [{"producto_id": self.producto.pk, "cantidad": 1.5}]},
            {"items": [{"producto_id": self.producto.pk, "cantidad": 21}]},
            {"items": [{"producto_id": self.producto.pk, "cantidad": 1},
                       {"producto_id": 99999, "cantidad": 1}]},
        ):
            with self.subTest(cambios=cambios):
                self.assertEqual(self.crear_operador(**cambios).status_code, 400)
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(RegistroPedido.objects.exists())

    def test_cliente_final_exige_nombre_y_telefono(self):
        datos = self.datos()
        datos.pop("cliente")
        datos.update(cliente_final=True, contacto_nombre=" ", contacto_telefono="")
        self.client.force_authenticate(self.operador)
        response = self.client.post("/api/management/orders/", datos, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("contacto_nombre", response.data)
        self.assertIn("contacto_telefono", response.data)
        self.assertFalse(Pedido.objects.exists())

    def test_cliente_solo_puede_crear_para_si_mismo(self):
        self.client.force_authenticate(self.titular)
        otro_cliente = self.otro.cliente_credencial.cliente
        respuesta = self.client.post(
            "/api/orders/", self.datos(cliente=otro_cliente.pk, operador_creador=self.operador.pk),
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertEqual(respuesta.data["cliente"], self.cliente.pk)
        self.assertIsNone(respuesta.data["operador_creador"])
        self.assertEqual(respuesta.data["modalidad"], "domicilio")
        self.assertEqual(respuesta.data["metodo_pago"], "efectivo")

    def test_solo_titular_puede_consultar_y_cancelar(self):
        pedido = self.crear_operador().data["id_pedido"]
        detalle = f"/api/orders/{pedido}/"
        cancelar = f"{detalle}cancel/"
        self.client.force_authenticate(self.otro)
        self.assertEqual(self.client.get("/api/orders/").data, [])
        self.assertEqual(self.client.get(detalle).status_code, 404)
        self.assertEqual(self.client.post(cancelar).status_code, 404)
        self.client.force_authenticate(self.titular)
        self.assertEqual(self.client.get("/api/orders/").data[0]["id_pedido"], pedido)
        self.assertEqual(self.client.post(cancelar).status_code, 200)
        self.assertEqual(self.client.post(cancelar).status_code, 400)
        self.assertEqual(self.client.get(detalle).data["estado_pedido"], Pedido.Estado.CANCELADO)
        historial = Pedido.objects.get(pk=pedido).historial_estados.get()
        self.assertEqual(historial.usuario, self.titular)
        self.assertEqual(historial.estado_anterior, Pedido.Estado.PENDIENTE)
        self.assertEqual(historial.estado_nuevo, Pedido.Estado.CANCELADO)
        self.client.force_authenticate(self.cocina)
        cola = self.client.get("/api/pedidos/cocina/").data["pedidos_por_estado"]
        self.assertFalse(any(cola.values()))

    def test_cocina_ya_inicio_preparacion(self):
        pedido = self.crear_operador().data["id_pedido"]
        self.client.force_authenticate(self.cocina)
        respuesta = self.client.patch(f"/api/pedidos/{pedido}/estado/", {"estado": "Preparando"}, format="json")
        self.assertEqual(respuesta.status_code, 200)
        self.client.force_authenticate(self.titular)
        self.assertEqual(self.client.post(f"/api/orders/{pedido}/cancel/").status_code, 400)
        self.assertEqual(Pedido.objects.get(pk=pedido).estado_pedido, Pedido.Estado.PREPARANDO)

    def test_pedido_anterior_sin_datos_de_captura_sigue_consultable(self):
        pedido = Pedido.objects.create(cliente=self.cliente, sede=self.sede, direccion_entrega="Casa 5")
        self.client.force_authenticate(self.titular)
        respuesta = self.client.get(f"/api/orders/{pedido.pk}/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.data["metodo_pago"])
        self.assertIsNone(respuesta.data["operador_creador"])
