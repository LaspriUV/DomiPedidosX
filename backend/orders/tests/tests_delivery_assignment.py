from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from orders.models import (
    Ciudad,
    Cliente,
    Departamento,
    Notificacion,
    Pedido,
    PerfilTrabajador,
    Repartidor,
    Sede,
)

User = get_user_model()


class DeliveryAssignmentIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        dep = Departamento.objects.create(nombre_departamento="Valle")
        ciudad = Ciudad.objects.create(nombre_ciudad="Cali", departamento=dep)
        self.sede = Sede.objects.create(
            nombre_sede="Sede Norte",
            barrio_sede="Granada",
            ciudad=ciudad,
            direccion="Av 9N # 10-20",
            horario_atencion_apertura=time(8, 0),
            horario_atencion_cierre=time(22, 0),
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="100200300",
            nombres="Laura",
            apellidos="Gomez",
            correo_cliente="laura@test.com",
            fecha_nacimiento=date(1996, 5, 10),
            latitud=Decimal("3.451600"),
            longitud=Decimal("-76.532000"),
        )
        self.operador = User.objects.create_user(
            username="operador1",
            email="operador1@test.com",
            password="Password123!",
            is_staff=True,
        )
        PerfilTrabajador.objects.create(
            usuario=self.operador,
            rol=PerfilTrabajador.Rol.OPERADOR,
            sede=self.sede,
        )
        self.user_rep_1 = User.objects.create_user(
            username="rep1", email="rep1@test.com", password="Password123!", is_staff=True
        )
        self.user_rep_2 = User.objects.create_user(
            username="rep2", email="rep2@test.com", password="Password123!", is_staff=True
        )
        self.pedido = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede,
            estado_pedido=Pedido.Estado.LISTO,
            direccion_entrega="Calle 15 # 8-40",
        )
        self.client.force_authenticate(user=self.operador)

    def _crear_repartidor(self, cedula, telefono, user, estado="Disponible", lat=None, lon=None):
        return Repartidor.objects.create(
            cedula_repartidor=cedula,
            nombre_repartidor=f"Rep {cedula}",
            apellido_repartidor="Test",
            telefono_repartidor=telefono,
            tipo_vehiculo="Moto",
            placa_vehiculo=f"PLT{cedula[-3:]}",
            estado_operativo=estado,
            sede=self.sede,
            usuario=user,
            latitud=lat,
            longitud=lon,
        )

    def test_asignacion_automatica_elige_menor_carga_y_cercania_y_notifica(self):
        # Repartidor 1: tiene 1 pedido activo y está lejos
        rep_ocupado = self._crear_repartidor(
            "111", "3001111111", self.user_rep_1,
            lat=Decimal("3.500000"), lon=Decimal("-76.600000"),
        )
        pedido_previo = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.sede,
            repartidor=rep_ocupado,
            estado_pedido=Pedido.Estado.EN_CAMINO,
            direccion_entrega="Otra dir",
        )
        Pedido.objects.filter(pk=pedido_previo.pk).update(
            fecha_hora_pedido=timezone.now() - timedelta(minutes=25)
        )

        # Repartidor 2: 0 pedidos activos y más cercano al cliente
        rep_optimo = self._crear_repartidor(
            "222", "3002222222", self.user_rep_2,
            lat=Decimal("3.452000"), lon=Decimal("-76.532500"),
        )

        response = self.client.post(
            f"/api/pedidos/{self.pedido.id_pedido}/asignar/",
            {"modo": "automatico"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["repartidor"]["id_repartidor"],
            rep_optimo.id_repartidor,
        )

        # Verificar persistencia en BD
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.repartidor_id, rep_optimo.id_repartidor)

        # Verificar notificación web creada para el repartidor asignado
        self.assertTrue(
            Notificacion.objects.filter(
                usuario=self.user_rep_2,
                pedido=self.pedido,
                leida=False,
            ).exists()
        )

        # Verificar que el repartidor puede consultar y leer su notificación
        self.client.force_authenticate(user=self.user_rep_2)
        notif_resp = self.client.get("/api/notificaciones/?solo_no_leidas=true")
        self.assertEqual(notif_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(notif_resp.data), 1)

    def test_asignacion_manual_exitosa(self):
        rep = self._crear_repartidor("333", "3003333333", self.user_rep_1)

        response = self.client.post(
            f"/api/pedidos/{self.pedido.id_pedido}/asignar/",
            {"modo": "manual", "repartidor_id": rep.id_repartidor},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.repartidor_id, rep.id_repartidor)

    def test_asignacion_sin_repartidores_disponibles_retorna_409(self):
        self._crear_repartidor("444", "3004444444", self.user_rep_1, estado="Inactivo")

        response = self.client.post(
            f"/api/pedidos/{self.pedido.id_pedido}/asignar/",
            {"modo": "automatico"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.pedido.refresh_from_db()
        self.assertIsNone(self.pedido.repartidor_id)