from datetime import time
from django.contrib.auth import get_user_model
from orders.models import (Categoria, Ciudad, Cliente, CredencialCliente, Departamento,
                           Inventario, PerfilPersonal, Producto, Sede)
from service_rules.models import ConfiguracionServicio, ZonaCobertura


def prepare(case):
    dep = Departamento.objects.create(nombre_departamento="S3")
    city = Ciudad.objects.create(nombre_ciudad="S3", departamento=dep)
    branches = []
    for name in ("Centro", "Norte"):
        branch = Sede.objects.create(nombre_sede=name, direccion=name, barrio_sede=name, ciudad=city,
            horario_atencion_apertura=time(0, 0), horario_atencion_cierre=time(23, 59, 59), dias_atencion=list(range(7)))
        ConfiguracionServicio.objects.create(sede=branch, validar_cobertura=True, max_pedidos_activos=2)
        ZonaCobertura.objects.create(sede=branch, nombre="Cali", latitud="3.451600", longitud="-76.532000", radio_km=4)
        branches.append(branch)
    case.branch, case.other = branches
    User = get_user_model()
    case.user = User.objects.create_user("cliente", "cliente@example.org", "ClavePrueba-489!")
    case.customer = Cliente.objects.create(tipo_documento="CC", numero_documento="123", nombres="Cliente",
        apellidos="S3", correo_cliente="cliente@example.org", fecha_nacimiento="2000-01-01", direccion_residencia="Calle 1")
    CredencialCliente.objects.create(usuario=case.user, cliente=case.customer)
    case.operator = User.objects.create_user("operador", is_staff=True)
    PerfilPersonal.objects.create(usuario=case.operator, rol="operator", sede=case.branch)
    case.category = Categoria.objects.create(nombre="Comida", sede=case.branch)
    case.product = Producto.objects.create(nombre_producto="Pizza", codigo_de_barras="pizza", tipo_de_producto="Comida",
        categoria=case.category, sede=case.branch, precio_compra=5000, precio_venta=10000)
    case.inventory = Inventario.objects.create(sede=case.branch, producto=case.product, cantidad_disponible=20, stock_minimo=5)
    case.data = {"sede": case.branch.pk, "direccion_entrega": "Calle 1",
        "latitud_entrega": "3.451600", "longitud_entrega": "-76.532000",
        "metodo_pago": "efectivo", "items": [{"producto_id": case.product.pk, "cantidad": 2}]}
