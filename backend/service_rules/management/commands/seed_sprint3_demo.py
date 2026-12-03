"""Datos explícitos de demostración. No modificar registros ajenos a esta demo."""
import os
from datetime import time

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from orders.models import (Categoria, Ciudad, Cliente, CredencialCliente, Departamento,
                           DetallePedido, Inventario, Pedido, PerfilPersonal, Producto, Sede)
from service_rules.models import ConfiguracionServicio, ZonaCobertura


class Command(BaseCommand):
    help = "Crea dos sedes y cuentas de prueba S3; requiere DOMI_DEMO_PASSWORD. No restablece datos existentes."

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.getenv("DOMI_DEMO_PASSWORD", "")
        if len(password) < 12:
            raise CommandError("Define DOMI_DEMO_PASSWORD con al menos 12 caracteres para las cuentas nuevas de la demo.")
        dep, _ = Departamento.objects.get_or_create(nombre_departamento="Demo Sprint 3")
        city, _ = Ciudad.objects.get_or_create(nombre_ciudad="Cali Demo S3", defaults={"departamento": dep})
        branches = []
        for suffix, capacity in [("Centro", 5), ("Saturada", 1)]:
            branch, _ = Sede.objects.get_or_create(direccion=f"DEMO-S3-{suffix}", defaults={
                "nombre_sede": f"Demo S3 {suffix}", "barrio_sede": "Demo",
                "ciudad": city, "horario_atencion_apertura": time(0, 0), "horario_atencion_cierre": time(23, 59),
                "dias_atencion": list(range(7)),
            })
            branches.append(branch)
            ConfiguracionServicio.objects.get_or_create(sede=branch, defaults={"validar_cobertura": True, "max_pedidos_activos": capacity})
            ZonaCobertura.objects.get_or_create(sede=branch, nombre="Centro de Cali (demo)", defaults={
                "latitud": "3.451600", "longitud": "-76.532000", "radio_km": "4.00",
            })
            category, _ = Categoria.objects.get_or_create(sede=branch, nombre="Demo S3")
            product, _ = Producto.objects.get_or_create(codigo_de_barras=f"DEMO-S3-{suffix}", defaults={
                "nombre_producto": f"Pizza S3 {suffix}", "categoria": category, "sede": branch,
                "tipo_de_producto": "Demo S3", "precio_compra": 10000, "precio_venta": 20000,
                "tiempo_preparacion": 15, "imagen_url": "https://placehold.co/600x400/png?text=Pizza+S3",
            })
            Inventario.objects.get_or_create(sede=branch, producto=product, defaults={
                "cantidad_disponible": 6 if suffix == "Centro" else 30, "stock_minimo": 10, "stock_maximo": 100,
            })
        User = get_user_model()
        customer, created = User.objects.get_or_create(username="s3.cliente@example.org", defaults={"email": "s3.cliente@example.org"})
        if created:
            customer.set_password(password)
            customer.save()
        profile, _ = Cliente.objects.get_or_create(correo_cliente="s3.cliente@example.org", defaults={
            "tipo_documento": "CC", "numero_documento": "DEMO-S3", "nombres": "Cliente", "apellidos": "Sprint 3",
            "fecha_nacimiento": "2000-01-01", "direccion_residencia": "Centro de Cali, punto de prueba S3",
            "latitud": "3.451600", "longitud": "-76.532000",
        })
        CredencialCliente.objects.get_or_create(usuario=customer, defaults={"cliente": profile})
        operator, created = User.objects.get_or_create(username="s3.operador", defaults={"is_staff": True})
        if created:
            operator.set_password(password)
            operator.save()
        PerfilPersonal.objects.get_or_create(usuario=operator, defaults={"rol": "operator", "sede": branches[0]})
        order, created = Pedido.objects.get_or_create(sede=branches[1], cliente=profile,
            notas_cliente="DEMO-S3: pedido que ocupa la última plaza", defaults={"direccion_entrega": profile.direccion_residencia})
        if created:
            product = Producto.objects.get(codigo_de_barras="DEMO-S3-Saturada")
            DetallePedido.objects.create(pedido=order, producto=product, cantidad=1, precio_unitario_aplicado=product.precio_venta)
        self.stdout.write(self.style.SUCCESS("Demo S3 lista. Cliente: s3.cliente@example.org · Operador: s3.operador. Las cuentas existentes conservan su contraseña."))
