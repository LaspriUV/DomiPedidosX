from datetime import date, datetime, time
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from orders.models import (
    Ciudad,
    Cliente,
    CredencialCliente,
    Departamento,
    DetallePedido,
    Notificacion,
    Pedido,
    Producto,
    Sede,
)
from orders.notifications import _fecha_local
from orders.order_state_machine import registrar_cambio_bajo_bloqueo

User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="no-reply@domipedidosx.local",
)
class OrderEmailNotificationsTests(TestCase):
    def setUp(self):
        depto = Departamento.objects.create(nombre_departamento="Valle del Cauca")
        ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=depto)
        self.sede = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=ciudad,
            direccion="Av 9N # 15-20",
            activa=True,
            dias_atencion=[0, 1, 2, 3, 4, 5, 6],
            horario_atencion_apertura=time(0, 0),
            horario_atencion_cierre=time(23, 59),
        )
        self.user = User.objects.create_user(
            username="cliente_correo",
            email="laura@example.com",
            password="Password123!",
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="1144001122",
            nombres="Laura",
            apellidos="Gómez",
            telefono_cliente="3001234567",
            correo_cliente="laura@example.com",
            direccion_residencia="Calle 10 # 20-30",
            fecha_nacimiento=date(1998, 5, 10),
        )
        CredencialCliente.objects.create(cliente=self.cliente, usuario=self.user)

        self.producto = Producto.objects.create(
            codigo_de_barras="7701234567890",
            nombre_producto="Hamburguesa Artesanal",
            tipo_de_producto="Comida",
            activo=True,
            precio_compra=Decimal("10000.00"),
            precio_venta=Decimal("22000.00"),
            sede=self.sede,
        )

    def test_fecha_local_acepta_datetime_naive(self):
        fecha = datetime(2026, 12, 4, 19, 32)

        fecha_local = _fecha_local(fecha)

        self.assertTrue(timezone.is_aware(fecha_local))
        self.assertEqual(fecha_local.hour, 19)

    def test_error_inesperado_del_correo_no_rompe_creacion_pedido(self):
        with (
            patch("orders.signals.verificar_y_notificar_umbral_capacidad"),
            patch(
                "orders.signals.enviar_correo_confirmacion_pedido",
                side_effect=ValueError("fecha inválida"),
            ),
            self.assertLogs("orders.signals", level="ERROR"),
            self.captureOnCommitCallbacks(execute=True),
        ):
            pedido = Pedido.objects.create(
                cliente=self.cliente,
                sede=self.sede,
                direccion_entrega="Calle 10 # 20-30",
            )

        self.assertTrue(Pedido.objects.filter(pk=pedido.pk).exists())

    def test_hu_g1_envia_correo_confirmacion_con_resumen_y_total(self):
        with self.captureOnCommitCallbacks(execute=True):
            pedido = Pedido.objects.create(
                cliente=self.cliente,
                sede=self.sede,
                direccion_entrega="Calle 10 # 20-30",
                tarifa_domicilio=Decimal("4000.00"),
            )
            DetallePedido.objects.create(
                pedido=pedido,
                producto=self.producto,
                cantidad=2,
                precio_unitario_aplicado=Decimal("22000.00"),
            )

        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ["laura@example.com"])
        self.assertIn(f"#{pedido.id_pedido}", correo.subject)
        self.assertIn("Hamburguesa Artesanal", correo.body)
        self.assertIn("2x Hamburguesa Artesanal", correo.body)
        self.assertIn("$44,000.00", correo.body)
        self.assertIn("$4,000.00", correo.body)
        self.assertIn("$48,000.00", correo.body)
        self.assertTrue(
            Notificacion.objects.filter(
                usuario=self.user,
                pedido=pedido,
                tipo="confirmacion_pedido",
            ).exists()
        )

    def test_hu_g3_envia_correo_al_cancelar_pedido_via_endpoint(self):
        with self.captureOnCommitCallbacks(execute=True):
            pedido = Pedido.objects.create(
                cliente=self.cliente,
                sede=self.sede,
                direccion_entrega="Calle 10 # 20-30",
                tarifa_domicilio=Decimal("4000.00"),
            )
            DetallePedido.objects.create(
                pedido=pedido,
                producto=self.producto,
                cantidad=1,
                precio_unitario_aplicado=Decimal("22000.00"),
            )

        mail.outbox.clear()

        client = APIClient()
        client.force_authenticate(user=self.user)
        with self.captureOnCommitCallbacks(execute=True):
            response = client.post(f"/api/orders/{pedido.id_pedido}/cancel/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ["laura@example.com"])
        self.assertIn("cancelado", correo.subject.lower())
        self.assertIn(f"#{pedido.id_pedido}", correo.subject)
        self.assertIn("Hamburguesa Artesanal", correo.body)
        self.assertIn("$26,000.00", correo.body)
        self.assertTrue(
            Notificacion.objects.filter(
                usuario=self.user,
                pedido=pedido,
                tipo="cancelacion_pedido",
            ).exists()
        )

    @patch("orders.notifications.send_mail", side_effect=RuntimeError("SMTP caído"))
    def test_fallo_smtp_no_rompe_cancelacion_ni_transaccion(self, _mock_send):
        pedido = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede,
            direccion_entrega="Calle 10 # 20-30",
        )
        with self.captureOnCommitCallbacks(execute=True):
            registrar_cambio_bajo_bloqueo(
                pedido, Pedido.Estado.CANCELADO, self.user, "customer"
            )

        pedido.refresh_from_db()
        self.assertEqual(pedido.estado_pedido, Pedido.Estado.CANCELADO)