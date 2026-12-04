import os
from datetime import time, timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from order_entry.models import RegistroPedido
from orders.models import (Categoria, Ciudad, Cliente, CredencialCliente, Departamento, DetallePedido,
                           HistorialEstadoPedido, Inventario, Pedido, PerfilPersonal, Producto, Repartidor, Sede)
from service_rules.models import ConfiguracionServicio, UbicacionEntrega, ZonaCobertura


class Command(BaseCommand):
    help = 'Crea escenarios S4 aislados e idempotentes; requiere DOMI_DEMO_PASSWORD (mínimo 12 caracteres).'

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.getenv('DOMI_DEMO_PASSWORD', '')
        if len(password) < 12:
            raise CommandError('Define DOMI_DEMO_PASSWORD con al menos 12 caracteres.')
        User = get_user_model()
        def user(name, role=None, branch=None):
            u, created = User.objects.get_or_create(username=name, defaults={'is_staff': bool(role), 'email': name if '@' in name else ''})
            if created:
                u.set_password(password); u.save()
            if role: PerfilPersonal.objects.get_or_create(usuario=u, defaults={'rol': role, 'sede': branch})
            return u
        dep, _ = Departamento.objects.get_or_create(nombre_departamento='Demo Sprint 4')
        city, _ = Ciudad.objects.get_or_create(nombre_ciudad='Cali Demo S4', defaults={'departamento': dep})
        branches, products = [], []
        for suffix, capacity in [('Centro', 4), ('Norte', 6)]:
            branch, _ = Sede.objects.get_or_create(direccion=f'DEMO-S4-{suffix}', defaults={
                'nombre_sede': f'Demo S4 {suffix}', 'barrio_sede': 'Demo', 'ciudad': city,
                'dias_atencion': list(range(7)), 'horario_atencion_apertura': time(0, 0), 'horario_atencion_cierre': time(23, 59, 59)})
            ConfiguracionServicio.objects.get_or_create(sede=branch, defaults={'validar_cobertura': True, 'max_pedidos_activos': 20, 'capacidad_cocina': capacity, 'minutos_reparto': 15})
            ZonaCobertura.objects.get_or_create(sede=branch, nombre=f'Zona S4 {suffix}', defaults={'latitud': '3.451600', 'longitud': '-76.532000', 'radio_km': 4})
            cat, _ = Categoria.objects.get_or_create(sede=branch, nombre='Demo S4')
            product, _ = Producto.objects.get_or_create(codigo_de_barras=f'DEMO-S4-{suffix}', defaults={
                'nombre_producto': f'Pizza S4 {suffix}', 'sede': branch, 'categoria': cat, 'tipo_de_producto': 'Demo S4',
                'precio_compra': 10000, 'precio_venta': 20000, 'tiempo_preparacion': 15})
            Inventario.objects.get_or_create(sede=branch, producto=product, defaults={'cantidad_disponible': 100, 'stock_maximo': 200})
            branches.append(branch); products.append(product)
        admin = user('s4.admin', 'admin', branches[0])
        kitchen = user('s4.cocina', 'kitchen', branches[0])
        courier_user = user('s4.repartidor', 'courier', branches[0])
        courier, _ = Repartidor.objects.get_or_create(usuario=courier_user, defaults={
            'cedula_repartidor': 'DEMO-S4', 'nombre_repartidor': 'Camilo', 'apellido_repartidor': 'Demo S4',
            'telefono_repartidor': '3004004004', 'tipo_vehiculo': 'Moto', 'placa_vehiculo': 'DEM04',
            'estado_operativo': 'Disponible', 'sede': branches[0]})
        customer_user = user('s4.cliente@example.org')
        customer, _ = Cliente.objects.get_or_create(correo_cliente='s4.cliente@example.org', defaults={
            'tipo_documento': 'CC', 'numero_documento': 'DEMO-S4', 'nombres': 'Ana', 'apellidos': 'Demo S4',
            'telefono_cliente': '3004004001', 'fecha_nacimiento': '2000-01-01', 'direccion_residencia': 'Centro de Cali, demo S4',
            'latitud': '3.451600', 'longitud': '-76.532000'})
        CredencialCliente.objects.get_or_create(usuario=customer_user, defaults={'cliente': customer})
        Cliente.objects.get_or_create(correo_cliente='s4.sinpedidos@example.org', defaults={
            'tipo_documento': 'CC', 'numero_documento': 'DEMO-S4-VACIO', 'nombres': 'Luis', 'apellidos': 'Sin pedidos S4',
            'telefono_cliente': '3004004002', 'fecha_nacimiento': '2000-01-01'})
        now = timezone.now()
        tracking_id = None
        for index, state in enumerate(['Pendiente', 'Preparando', 'Entregado', 'Cancelado', 'En Camino']):
            order, created = Pedido.objects.get_or_create(sede=branches[0], cliente=customer,
                notas_cliente=f'DEMO-S4: escenario {index + 1}', defaults={'estado_pedido': state, 'direccion_entrega': customer.direccion_residencia,
                'repartidor': courier if state in ['Entregado', 'En Camino'] else None})
            if index == 0: tracking_id = order.pk
            if not created: continue
            placed = now - timedelta(minutes=50 if state in ['Entregado', 'Cancelado'] else 5)
            Pedido.objects.filter(pk=order.pk).update(fecha_hora_pedido=placed)
            DetallePedido.objects.create(pedido=order, producto=products[0], cantidad=1, precio_unitario_aplicado=20000, subtotal_linea=20000)
            if state != 'Cancelado':
                inventory = Inventario.objects.select_for_update().get(sede=branches[0], producto=products[0])
                inventory.cantidad_disponible -= 1; inventory.save(update_fields=['cantidad_disponible'])
            RegistroPedido.objects.create(pedido=order, modalidad='domicilio', metodo_pago='efectivo')
            UbicacionEntrega.objects.create(pedido=order, latitud='3.451600', longitud='-76.532000')
            transitions = {'Pendiente': [], 'Preparando': [('Preparando', 2)], 'En Camino': [('Preparando', 2), ('En Camino', 4)],
                           'Entregado': [('Preparando', 5), ('En Camino', 15), ('Entregado', 30)], 'Cancelado': [('Cancelado', 10)]}[state]
            previous = 'Pendiente'
            for target, minutes in transitions:
                HistorialEstadoPedido.objects.create(pedido=order, estado_anterior=previous, estado_nuevo=target,
                    usuario=courier_user if target == 'Entregado' else kitchen if target != 'Cancelado' else admin,
                    rol_usuario='courier' if target == 'Entregado' else 'kitchen' if target != 'Cancelado' else 'admin',
                    fecha_hora=placed + timedelta(minutes=minutes))
                previous = target
        self.stdout.write(self.style.SUCCESS(f'Demo S4 lista. Admin: s4.admin · Cocina: s4.cocina · Cliente: s4.cliente@example.org · Pedido de seguimiento: #{tracking_id}. Las cuentas y datos existentes se conservan.'))
