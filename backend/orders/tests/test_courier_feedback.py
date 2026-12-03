from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from order_entry.models import RegistroPedido
from orders.models import (
    Ciudad,
    Cliente,
    CredencialCliente,
    Departamento,
    Pedido,
    Repartidor,
    Sede,
)


class CalificacionRepartidorTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.cliente_user = user_model.objects.create_user(
            username="cliente-califica",
            email="cliente-califica@example.com",
            password="Password123!",
        )
        self.cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="123456789",
            nombres="Ana",
            apellidos="Gómez",
            correo_cliente="cliente-califica@example.com",
            fecha_nacimiento="1998-05-10",
        )
        CredencialCliente.objects.create(
            usuario=self.cliente_user,
            cliente=self.cliente,
        )
        self.otro_user = user_model.objects.create_user(
            username="otro-cliente",
            email="otro-cliente@example.com",
            password="Password123!",
        )
        otro_cliente = Cliente.objects.create(
            tipo_documento="CC",
            numero_documento="987654321",
            nombres="Luis",
            apellidos="Pérez",
            correo_cliente="otro-cliente@example.com",
            fecha_nacimiento="1997-04-20",
        )
        CredencialCliente.objects.create(usuario=self.otro_user, cliente=otro_cliente)

        ciudad = Ciudad.objects.create(
            nombre_ciudad="Cali",
            departamento=Departamento.objects.create(nombre_departamento="Valle"),
        )
        sede = Sede.objects.create(
            nombre_sede="Sede Centro",
            barrio_sede="Centro",
            ciudad=ciudad,
            direccion="Carrera 10 # 5-20",
            horario_atencion_apertura="08:00",
            horario_atencion_cierre="22:00",
        )
        repartidor = Repartidor.objects.create(
            cedula_repartidor="900001",
            nombre_repartidor="Carlos",
            apellido_repartidor="Ruiz",
            telefono_repartidor="3009000001",
            tipo_vehiculo="Moto",
            placa_vehiculo="ABC123",
            sede=sede,
        )
        self.pedido = Pedido.objects.create(
            cliente=self.cliente,
            sede=sede,
            repartidor=repartidor,
            estado_pedido=Pedido.Estado.ENTREGADO,
            direccion_entrega="Calle 4",
        )
        RegistroPedido.objects.create(
            pedido=self.pedido,
            modalidad=RegistroPedido.Modalidad.DOMICILIO,
            metodo_pago=RegistroPedido.MetodoPago.EFECTIVO,
        )
        self.url = f"/api/orders/{self.pedido.pk}/calificar-repartidor/"

    def test_cliente_califica_un_pedido_entregado_y_ve_observacion_en_el_pedido(self):
        self.client.force_authenticate(self.cliente_user)
        response = self.client.post(
            self.url,
            {
                "calificacion_repartidor": 5,
                "observacion_repartidor": "Llegó rápido y fue muy amable.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.calificacion_repartidor, 5)
        self.assertEqual(
            self.pedido.observacion_repartidor,
            "Llegó rápido y fue muy amable.",
        )

        detalle = self.client.get(f"/api/orders/{self.pedido.pk}/")
        self.assertEqual(detalle.status_code, status.HTTP_200_OK)
        self.assertEqual(detalle.data["calificacion_repartidor"], 5)
        self.assertEqual(
            detalle.data["observacion_repartidor"],
            "Llegó rápido y fue muy amable.",
        )
        self.assertFalse(detalle.data["puede_calificar_repartidor"])

        repetida = self.client.post(
            self.url,
            {"calificacion_repartidor": 1},
            format="json",
        )
        self.assertEqual(repetida.status_code, status.HTTP_409_CONFLICT)

    def test_solo_cliente_propietario_puede_calificar_entregas_con_repartidor(self):
        self.client.force_authenticate(self.otro_user)
        no_es_propietario = self.client.post(
            self.url,
            {"calificacion_repartidor": 4},
            format="json",
        )
        self.assertEqual(no_es_propietario.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(self.cliente_user)
        pedido_pendiente = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.pedido.sede,
            estado_pedido=Pedido.Estado.PENDIENTE,
            direccion_entrega="Calle 5",
        )
        no_entregado = self.client.post(
            f"/api/orders/{pedido_pendiente.pk}/calificar-repartidor/",
            {"calificacion_repartidor": 4},
            format="json",
        )
        self.assertEqual(no_entregado.status_code, status.HTTP_400_BAD_REQUEST)

        sin_repartidor = Pedido.objects.create(
            cliente=self.cliente,
            sede=self.pedido.sede,
            estado_pedido=Pedido.Estado.ENTREGADO,
            direccion_entrega="Calle 6",
        )
        no_asignado = self.client.post(
            f"/api/orders/{sin_repartidor.pk}/calificar-repartidor/",
            {"calificacion_repartidor": 4},
            format="json",
        )
        self.assertEqual(no_asignado.status_code, status.HTTP_400_BAD_REQUEST)

    def test_calificacion_fuera_del_rango_de_uno_a_cinco_se_rechaza(self):
        self.client.force_authenticate(self.cliente_user)
        response = self.client.post(
            self.url,
            {"calificacion_repartidor": 6},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
