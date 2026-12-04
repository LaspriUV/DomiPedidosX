from datetime import date, time, timedelta, datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from order_entry.models import CLIENTE_FINAL_CORREO, RegistroPedido
from orders.models import (
    Categoria,
    Ciudad,
    Cliente,
    CredencialCliente,
    Departamento,
    DetallePedido,
    Inventario,
    Notificacion,
    Pedido,
    PerfilTrabajador,
    Producto,
    Promocion,
    Repartidor,
    Sede,
    TopeCapacidadSede,
    UsoPromocion,
)

User = get_user_model()


class BaseSprint34TestCase(APITestCase):
    """Escenario base aislado para las pruebas de Sprint 3 y Sprint 4."""

    def setUp(self):
        self.depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        self.ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=self.depto)

        # Horario 00:00 a 23:59 para que las pruebas no dependan de la hora del reloj local
        self.sede_norte = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=self.ciudad,
            direccion="Av 9N # 10-20",
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
)
        self.sede_sur = Sede.objects.create(
            nombre_sede="Sede Sur",
            barrio_sede="Ciudad Jardín",
            ciudad=self.ciudad,
            direccion="Cra 100 # 15-30",
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
)

        self.cat_norte = Categoria.objects.create(
            nombre="Pizzas", descripcion="Pizzas artesanales", sede=self.sede_norte
        )
        self.cat_sur = Categoria.objects.create(
            nombre="Pizzas Sur", descripcion="Pizzas sur", sede=self.sede_sur
        )

        self.pizza = Producto.objects.create(
            codigo_de_barras="S34-PIZ-001",
            nombre_producto="Pizza Pepperoni",
            tipo_de_producto="Pizzas",
            precio_compra=Decimal("14000.00"),
            precio_venta=Decimal("30000.00"),
            categoria=self.cat_norte,
            sede=self.sede_norte,
            imagen_url="https://example.com/pepperoni.jpg",
            tiempo_preparacion=20,
        )
        self.pizza_sur = Producto.objects.create(
            codigo_de_barras="S34-PIZ-002",
            nombre_producto="Pizza Hawaiana Sur",
            tipo_de_producto="Pizzas Sur",
            precio_compra=Decimal("14000.00"),
            precio_venta=Decimal("28000.00"),
            categoria=self.cat_sur,
            sede=self.sede_sur,
            imagen_url="https://example.com/hawaiana.jpg",
            tiempo_preparacion=18,
        )

        self.inv_pizza = Inventario.objects.create(
            producto=self.pizza, sede=self.sede_norte, cantidad_disponible=20, stock_minimo=5
        )
        self.inv_pizza_sur = Inventario.objects.create(
            producto=self.pizza_sur, sede=self.sede_sur, cantidad_disponible=20, stock_minimo=5
        )

        # Actores
        self.admin = User.objects.create_superuser(
            username="admin_s34", email="admin_s34@domi.test", password="Password123!"
        )
        self.operador_norte = self._crear_trabajador(
            "op_norte_s34", "op_norte@domi.test", PerfilTrabajador.Rol.OPERADOR, self.sede_norte
        )
        self.operador_sur = self._crear_trabajador(
            "op_sur_s34", "op_sur@domi.test", PerfilTrabajador.Rol.OPERADOR, self.sede_sur
        )
        self.cocina_norte = self._crear_trabajador(
            "cocina_norte_s34", "cocina@domi.test", PerfilTrabajador.Rol.COCINA, self.sede_norte
        )
        self.repartidor_user = self._crear_trabajador(
            "repartidor_norte_s34",
            "repartidor@domi.test",
            PerfilTrabajador.Rol.REPARTIDOR,
            self.sede_norte,
        )
        self.repartidor = Repartidor.objects.create(
            cedula_repartidor="900100200",
            nombre_repartidor="Mateo",
            apellido_repartidor="Ríos",
            telefono_repartidor="3105559988",
            tipo_vehiculo="Moto",
            placa_vehiculo="DOM123",
            estado_operativo=Repartidor.EstadoOperativo.DISPONIBLE,
            sede=self.sede_norte,
            usuario=self.repartidor_user,
        )

        self.cliente_user = User.objects.create_user(
            username="cliente_s34@domi.test",
            email="cliente_s34@domi.test",
            password="Password123!",
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="1090807060",
            nombres="Camila",
            apellidos="Mendoza",
            telefono_cliente="3154443322",
            correo_cliente="cliente_s34@domi.test",
            direccion_residencia="Calle 14 # 8-22",
            referencia_direccion="Barrio San Vicente",
            fecha_nacimiento=date(1999, 3, 15),
        )
        CredencialCliente.objects.create(cliente=self.cliente, usuario=self.cliente_user)

    def _crear_trabajador(self, username, email, rol, sede):
        user = User.objects.create_user(
            username=username, email=email, password="Password123!", is_staff=True
        )
        PerfilTrabajador.objects.create(usuario=user, rol=rol, sede=sede)
        return user


class TopeCapacidadTests(BaseSprint34TestCase):
    """Pruebas unitarias para HU-E1: Topes de capacidad por sede y franja horaria."""

    def test_admin_crud_topes_de_capacidad(self):
        self.client.force_authenticate(user=self.admin)

        # Crear
        crear = self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_norte.pk,
                "nombre_franja": "Almuerzo",
                "hora_inicio": "11:00:00",
                "hora_fin": "15:00:00",
                "max_pedidos_simultaneos": 10,
                "umbral_alerta_porcentaje": 80,
            },
            format="json",
        )
        self.assertEqual(crear.status_code, status.HTTP_201_CREATED, crear.data)
        tope_id = crear.data["id"]
        self.assertEqual(crear.data["max_pedidos_simultaneos"], 10)

        # Consultar listado filtrado por sede
        listar = self.client.get(
            f"/api/management/capacity-limits/?sede={self.sede_norte.pk}"
        )
        self.assertEqual(listar.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listar.data), 1)

        # Modificar
        editar = self.client.patch(
            f"/api/management/capacity-limits/{tope_id}/",
            {"max_pedidos_simultaneos": 15, "nombre_franja": "Almuerzo Pico"},
            format="json",
        )
        self.assertEqual(editar.status_code, status.HTTP_200_OK)
        self.assertEqual(editar.data["max_pedidos_simultaneos"], 15)
        self.assertEqual(editar.data["nombre_franja"], "Almuerzo Pico")

        # Eliminar
        borrar = self.client.delete(f"/api/management/capacity-limits/{tope_id}/")
        self.assertEqual(borrar.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(TopeCapacidadSede.objects.filter(pk=tope_id).exists())

    def test_validaciones_de_franja_y_solapamiento(self):
        self.client.force_authenticate(user=self.admin)

        # Hora fin <= hora inicio
        invalida = self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_norte.pk,
                "nombre_franja": "Inválida",
                "hora_inicio": "15:00:00",
                "hora_fin": "12:00:00",
                "max_pedidos_simultaneos": 5,
            },
            format="json",
        )
        self.assertEqual(invalida.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("hora_fin", invalida.data)

        # Crear primera franja válida
        self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_norte.pk,
                "nombre_franja": "Almuerzo",
                "hora_inicio": "11:00:00",
                "hora_fin": "15:00:00",
                "max_pedidos_simultaneos": 5,
            },
            format="json",
        )

        # Franja solapada en la misma sede -> rechazada
        solapada = self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_norte.pk,
                "nombre_franja": "Solapada",
                "hora_inicio": "14:00:00",
                "hora_fin": "17:00:00",
                "max_pedidos_simultaneos": 5,
            },
            format="json",
        )
        self.assertEqual(solapada.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("hora_inicio", solapada.data)

        # Franja contigua (no solapada) -> permitida
        contigua = self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_norte.pk,
                "nombre_franja": "Cena",
                "hora_inicio": "15:00:00",
                "hora_fin": "21:00:00",
                "max_pedidos_simultaneos": 8,
            },
            format="json",
        )
        self.assertEqual(contigua.status_code, status.HTTP_201_CREATED)

    def test_operador_solo_consulta_su_sede_y_no_puede_crear(self):
        TopeCapacidadSede.objects.create(
            sede=self.sede_norte,
            nombre_franja="Día Norte",
            hora_inicio=time(8, 0),
            hora_fin=time(22, 0),
            max_pedidos_simultaneos=5,
        )
        TopeCapacidadSede.objects.create(
            sede=self.sede_sur,
            nombre_franja="Día Sur",
            hora_inicio=time(8, 0),
            hora_fin=time(22, 0),
            max_pedidos_simultaneos=5,
        )

        self.client.force_authenticate(user=self.operador_norte)
        listar = self.client.get("/api/management/capacity-limits/")
        self.assertEqual(listar.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listar.data), 1)
        self.assertEqual(listar.data[0]["sede"], self.sede_norte.pk)

        crear = self.client.post(
            "/api/management/capacity-limits/",
            {
                "sede": self.sede_norte.pk,
                "nombre_franja": "Extra",
                "hora_inicio": "22:00:00",
                "hora_fin": "23:00:00",
                "max_pedidos_simultaneos": 3,
            },
            format="json",
        )
        self.assertEqual(crear.status_code, status.HTTP_403_FORBIDDEN)


class BloqueoCapacidadYAlternativasTests(BaseSprint34TestCase):
    """Pruebas unitarias para HU-E3: Bloqueo automático por capacidad y sugerencia de alternativas."""

    def test_bloquea_pedido_al_superar_capacidad_y_sugiere_sede_y_franja(self):
        # Configurar franja que cubre todo el día hasta 23:00 y otra franja posterior 23:00-23:55
        TopeCapacidadSede.objects.create(
            sede=self.sede_norte,
            nombre_franja="Franja Actual",
            hora_inicio=time(0, 0),
            hora_fin=time(23, 0),
            max_pedidos_simultaneos=1,
            umbral_alerta_porcentaje=80,
        )
        TopeCapacidadSede.objects.create(
            sede=self.sede_norte,
            nombre_franja="Franja Nocturna",
            hora_inicio=time(23, 0),
            hora_fin=time(23, 55),
            max_pedidos_simultaneos=5,
        )

        self.client.force_authenticate(user=self.cliente_user)
        payload = {
            "sede": self.sede_norte.pk,
            "direccion_entrega": "Calle 14 # 8-22",
            "items": [{"producto_id": self.pizza.pk, "cantidad": 1}],
        }

        fecha_prueba = timezone.make_aware(datetime(2026, 12, 3, 13, 0))

        # Primer pedido: entra dentro del tope (1/1)
        with patch("django.utils.timezone.localtime", return_value=fecha_prueba):
            resp_ok = self.client.post("/api/orders/", payload, format="json")
            self.assertEqual(resp_ok.status_code, status.HTTP_201_CREATED, resp_ok.data)
            pedido_id = resp_ok.data["id_pedido"]

            # Consultar estado de capacidad de la sede -> bloqueada con alternativas
            cap_resp = self.client.get(f"/api/branches/{self.sede_norte.pk}/capacity/")
            self.assertEqual(cap_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(cap_resp.data["bloqueada"])
            self.assertTrue(cap_resp.data["alerta_umbral"])
            self.assertEqual(cap_resp.data["porcentaje_ocupacion"], 100.0)
            self.assertEqual(
                cap_resp.data["alternativas"]["sedes_alternativas"][0]["id_sede"],
                self.sede_sur.pk,
            )
            self.assertEqual(
                cap_resp.data["alternativas"]["proximas_franjas"][0]["nombre_franja"],
                "Franja Nocturna",
            )

            # Segundo pedido simultáneo -> bloqueado con sugerencias de sede y franja
            resp_block = self.client.post("/api/orders/", payload, format="json")
            self.assertEqual(resp_block.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(resp_block.data["codigo"], "capacidad_alcanzada")
            self.assertIn("alternativas", resp_block.data)
            self.assertEqual(
                resp_block.data["alternativas"]["sedes_alternativas"][0]["id_sede"],
                self.sede_sur.pk,
            )
            self.assertEqual(
                resp_block.data["alternativas"]["proximas_franjas"][0]["nombre_franja"],
                "Franja Nocturna",
            )

            # Al cancelar el primer pedido, se libera el cupo y permite crear otro
            cancel_resp = self.client.post(f"/api/orders/{pedido_id}/cancel/")
            self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)

            resp_liberado = self.client.post("/api/orders/", payload, format="json")
            self.assertEqual(resp_liberado.status_code, status.HTTP_201_CREATED)

class CorreoCambioEstadoTests(BaseSprint34TestCase):
    """Pruebas unitarias para HU-G2: Correo automático al cambiar estado a Preparando o Entregado."""

    def test_envia_correo_en_preparacion_y_entregado_pero_no_en_camino(self):
        pedido = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede_norte,
            repartidor=self.repartidor,
            estado_pedido=Pedido.Estado.PENDIENTE,
            direccion_entrega="Calle 14 # 8-22",
        )
        DetallePedido.objects.create(
            pedido=pedido,
            producto=self.pizza,
            cantidad=2,
            precio_unitario_aplicado=self.pizza.precio_venta,
        )

        # 1. Cocina pasa a Preparando -> envía correo al cliente
        self.client.force_authenticate(user=self.cocina_norte)
        with self.captureOnCommitCallbacks(execute=True):
            r_prep = self.client.patch(
                f"/api/pedidos/{pedido.pk}/estado/",
                {"estado": Pedido.Estado.PREPARANDO},
                format="json",
            )
        self.assertEqual(r_prep.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.cliente.correo_cliente])
        self.assertIn("en preparación", mail.outbox[0].subject.lower())
        self.assertIn("Pizza Pepperoni", mail.outbox[0].body)
        self.assertTrue(
            Notificacion.objects.filter(
                usuario=self.cliente_user,
                pedido=pedido,
                tipo="cambio_estado_pedido",
            ).exists()
        )

        # 2. Cocina pasa a En Camino -> no dispara correo de HU-G2
        with self.captureOnCommitCallbacks(execute=True):
            r_camino = self.client.patch(
                f"/api/pedidos/{pedido.pk}/estado/",
                {"estado": Pedido.Estado.EN_CAMINO},
                format="json",
            )
        self.assertEqual(r_camino.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)

        # 3. Repartidor marca Entregado -> envía correo de entrega al cliente
        self.client.force_authenticate(user=self.repartidor_user)
        with self.captureOnCommitCallbacks(execute=True):
            r_ent = self.client.patch(
                f"/api/pedidos/{pedido.pk}/estado/",
                {"estado": Pedido.Estado.ENTREGADO},
                format="json",
            )
        self.assertEqual(r_ent.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, [self.cliente.correo_cliente])
        self.assertIn("entregado", mail.outbox[1].subject.lower())

    def test_omite_correo_para_cliente_final_generico(self):
        cliente_final = Cliente.objects.create(
            tipo_documento="NIT",
            numero_documento="CF-001",
            nombres="CLIENTE-FINAL",
            apellidos="",
            correo_cliente=CLIENTE_FINAL_CORREO,
            fecha_nacimiento=date(2000, 1, 1),
        )
        pedido = Pedido.objects.create(
            cliente=cliente_final,
            sede=self.sede_norte,
            estado_pedido=Pedido.Estado.PENDIENTE,
            direccion_entrega="",
        )
        self.client.force_authenticate(user=self.cocina_norte)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.patch(
                f"/api/pedidos/{pedido.pk}/estado/",
                {"estado": Pedido.Estado.PREPARANDO},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)


class NotificacionAsignacionRepartidorTests(BaseSprint34TestCase):
    """Pruebas unitarias para HU-G4: Notificación detallada y vista de pedidos asignados al repartidor."""

    def test_asignacion_envia_notificacion_detallada_y_correo_al_repartidor(self):
        pedido = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede_norte,
            estado_pedido=Pedido.Estado.EN_CAMINO,
            direccion_entrega="Calle 14 # 8-22 Apto 301",
            notas_cliente="Timbrar dos veces, sin cebolla",
        )
        RegistroPedido.objects.create(
            pedido=pedido,
            operador_creador=self.operador_norte,
            modalidad=RegistroPedido.Modalidad.DOMICILIO,
            metodo_pago=RegistroPedido.MetodoPago.EFECTIVO,
        )

        self.client.force_authenticate(user=self.operador_norte)
        assign_resp = self.client.post(
            f"/api/pedidos/{pedido.pk}/asignar/",
            {"modo": "manual", "repartidor_id": self.repartidor.id_repartidor},
            format="json",
        )
        self.assertEqual(assign_resp.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(assign_resp.data["notificacion_id"])

        # Correo enviado al repartidor con dirección y detalle
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.repartidor_user.email])
        self.assertIn("Calle 14 # 8-22 Apto 301", mail.outbox[0].body)
        self.assertIn("Barrio San Vicente", mail.outbox[0].body)
        self.assertIn("Timbrar dos veces, sin cebolla", mail.outbox[0].body)
        self.assertIn("3154443322", mail.outbox[0].body)

        # Repartidor consulta sus notificaciones -> incluye detalle estructurado
        self.client.force_authenticate(user=self.repartidor_user)
        notifs = self.client.get("/api/notificaciones/?solo_no_leidas=true")
        self.assertEqual(notifs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(notifs.data), 1)
        detalle = notifs.data[0]["detalle_pedido"]
        self.assertEqual(detalle["numero_pedido"], pedido.id_pedido)
        self.assertEqual(detalle["direccion"], "Calle 14 # 8-22 Apto 301")
        self.assertEqual(detalle["barrio"], "Barrio San Vicente")
        self.assertEqual(detalle["cliente"], "Camila Mendoza")
        self.assertEqual(detalle["pago"], "Efectivo")
        self.assertEqual(detalle["observacion"], "Timbrar dos veces, sin cebolla")
        self.assertEqual(detalle["telefono"], "3154443322")

        # Repartidor consulta /api/repartidor/pedidos/ -> muestra todos los campos del DoD
        vista_rep = self.client.get("/api/repartidor/pedidos/")
        self.assertEqual(vista_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(len(vista_rep.data), 1)
        item = vista_rep.data[0]
        self.assertEqual(item["numero_pedido"], pedido.id_pedido)
        self.assertEqual(item["direccion_entrega"], "Calle 14 # 8-22 Apto 301")
        self.assertEqual(item["barrio"], "Barrio San Vicente")
        self.assertEqual(item["cliente_nombre"], "Camila Mendoza")
        self.assertEqual(item["metodo_pago"], "efectivo")
        self.assertEqual(item["notas_cliente"], "Timbrar dos veces, sin cebolla")
        self.assertEqual(item["telefono_cliente"], "3154443322")
        self.assertTrue(item["asignado_a_mi"])


class ControlCupoDiarioPromocionesTests(BaseSprint34TestCase):
    """Pruebas unitarias para HU-E10: Control de cupos diarios de promociones."""

    def test_contabiliza_usos_y_bloquea_al_alcanzar_cupo_diario(self):
        hoy = timezone.localdate()

        # Operador crea promoción con cupo diario = 2
        self.client.force_authenticate(user=self.operador_norte)
        create_resp = self.client.post(
            "/api/management/promotions/",
            {
                "nombre": "Promo Pizza 20%",
                "codigo": "PIZZA20",
                "descripcion": "20% de descuento en sede norte",
                "tipo_descuento": "porcentaje",
                "valor_descuento": "20.00",
                "sede": self.sede_norte.pk,
                "fecha_inicio": str(hoy - timedelta(days=1)),
                "fecha_fin": str(hoy + timedelta(days=5)),
                "cupo_maximo_diario": 2,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED, create_resp.data)
        promo_id = create_resp.data["id"]

        # Promoción aparece en catálogo público con 2 cupos restantes
        pub_antes = self.client.get(f"/api/promotions/?sede={self.sede_norte.pk}")
        self.assertEqual(pub_antes.status_code, status.HTTP_200_OK)
        self.assertEqual(len(pub_antes.data), 1)
        self.assertEqual(pub_antes.data[0]["cupos_restantes_hoy"], 2)

        # Cliente valida promoción
        self.client.force_authenticate(user=self.cliente_user)
        val_resp = self.client.post(
            "/api/promotions/validate/",
            {"codigo": "pizza20", "sede": self.sede_norte.pk, "subtotal": "30000.00"},
            format="json",
        )
        self.assertEqual(val_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(val_resp.data["descuento_calculado"], "6000.00")
        self.assertEqual(val_resp.data["total_con_descuento"], "24000.00")

        # Pedido 1 y Pedido 2 consumen los 2 cupos del día
        payload = {
            "sede": self.sede_norte.pk,
            "direccion_entrega": "Calle 14 # 8-22",
            "codigo_promocion": "PIZZA20",
            "items": [{"producto_id": self.pizza.pk, "cantidad": 1}],
        }
        p1 = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(p1.status_code, status.HTTP_201_CREATED, p1.data)
        self.assertEqual(p1.data["promocion_aplicada"]["codigo"], "PIZZA20")
        self.assertEqual(p1.data["promocion_aplicada"]["descuento_aplicado"], "6000.00")

        p2 = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED, p2.data)

        # Cupo diario agotado -> desaparece del catálogo público y bloquea pedido 3
        pub_agotada = self.client.get(f"/api/promotions/?sede={self.sede_norte.pk}")
        self.assertEqual(pub_agotada.data, [])

        p3 = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(p3.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("codigo_promocion", p3.data)

        # Al cancelar Pedido 1, se libera 1 cupo y vuelve a permitir aplicarla hoy
        cancel = self.client.post(f"/api/orders/{p1.data['id_pedido']}/cancel/")
        self.assertEqual(cancel.status_code, status.HTTP_200_OK)

        p4 = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(p4.status_code, status.HTTP_201_CREATED)

        # Verificar que usos de ayer no cuentan contra el cupo de hoy
        promo = Promocion.objects.get(pk=promo_id)
        UsoPromocion.objects.filter(promocion=promo).update(
            fecha_uso=hoy - timedelta(days=1)
        )
        p5 = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(p5.status_code, status.HTTP_201_CREATED)

    def test_rechaza_promocion_vencida_o_de_otra_sede(self):
        hoy = timezone.localdate()
        Promocion.objects.create(
            nombre="Promo Vencida",
            codigo="VENCIDA",
            tipo_descuento="monto_fijo",
            valor_descuento=Decimal("5000.00"),
            sede=self.sede_norte,
            fecha_inicio=hoy - timedelta(days=10),
            fecha_fin=hoy - timedelta(days=1),
            cupo_maximo_diario=5,
        )
        Promocion.objects.create(
            nombre="Solo Sur",
            codigo="SOLOSUR",
            tipo_descuento="monto_fijo",
            valor_descuento=Decimal("5000.00"),
            sede=self.sede_sur,
            fecha_inicio=hoy - timedelta(days=1),
            fecha_fin=hoy + timedelta(days=5),
            cupo_maximo_diario=5,
        )

        self.client.force_authenticate(user=self.cliente_user)
        r_vencida = self.client.post(
            "/api/promotions/validate/",
            {"codigo": "VENCIDA", "sede": self.sede_norte.pk, "subtotal": "30000.00"},
            format="json",
        )
        self.assertEqual(r_vencida.status_code, status.HTTP_400_BAD_REQUEST)

        r_sede = self.client.post(
            "/api/promotions/validate/",
            {"codigo": "SOLOSUR", "sede": self.sede_norte.pk, "subtotal": "30000.00"},
            format="json",
        )
        self.assertEqual(r_sede.status_code, status.HTTP_400_BAD_REQUEST)


class HealthCheckTests(BaseSprint34TestCase):
    """Verificación del endpoint de salud para despliegues en producción (HU-H5)."""

    def test_health_check_ok(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data, {"status": "ok", "database": "ok"})
