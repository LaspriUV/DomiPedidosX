from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from orders.models import (
    Categoria,
    Ciudad,
    Departamento,
    Inventario,
    Producto,
    Sede,
)


MENU = (
    ("Hamburguesas", "Hamburguesa clásica", "18000", 18),
    ("Hamburguesas", "Hamburguesa doble queso", "24000", 20),
    ("Hamburguesas", "Hamburguesa de pollo", "19000", 18),
    ("Platos fuertes", "Perro caliente", "16000", 15),
    ("Platos fuertes", "Salchipapa personal", "17000", 18),
    ("Platos fuertes", "Salchipapa para compartir", "28000", 22),
    ("Platos fuertes", "Alitas BBQ (6 unidades)", "24000", 25),
    ("Acompañamientos", "Papas a la francesa", "9000", 12),
    ("Acompañamientos", "Arepa con queso", "7000", 10),
    ("Bebidas", "Limonada natural", "6000", 3),
    ("Bebidas", "Gaseosa personal", "4500", 2),
    ("Bebidas", "Agua en botella", "3500", 1),
)


class Command(BaseCommand):
    help = (
        "Desactiva el catálogo actual y carga un menú de restaurante casual "
        "en todas las sedes."
    )

    def handle(self, *args, **options):
        with transaction.atomic():
            departamento, _ = Departamento.objects.get_or_create(
                nombre_departamento="Valle del Cauca"
            )
            ciudad, _ = Ciudad.objects.get_or_create(
                nombre_ciudad="Cali", departamento=departamento
            )
            Sede.objects.get_or_create(
                direccion="Carrera 1 # 10-20",
                defaults={
                    "nombre_sede": "DomiPedidos Centro",
                    "barrio_sede": "Centro",
                    "ciudad": ciudad,
                    "horario_atencion_apertura": "16:00",
                    "horario_atencion_cierre": "01:00",
                },
            )

            Categoria.objects.all().update(activo=False)
            Producto.objects.all().update(activo=False)
            Inventario.objects.all().update(activo=False)

            sedes = Sede.objects.order_by("pk")
            productos_nuevos = 0
            for sede in sedes:
                categorias = {}
                for nombre, _, _, _ in MENU:
                    if nombre in categorias:
                        continue
                    categoria, _ = Categoria.objects.get_or_create(
                        nombre=nombre,
                        sede=sede,
                        defaults={
                            "descripcion": f"Productos de {nombre.lower()}.",
                        },
                    )
                    if not categoria.activo:
                        categoria.activo = True
                        categoria.save(update_fields=["activo"])
                    categorias[nombre] = categoria

                for sku, (nombre_categoria, nombre, precio, tiempo) in enumerate(
                    MENU, start=1
                ):
                    precio_venta = Decimal(precio)
                    codigo = f"DPX-{sede.pk}-{sku:03d}"
                    product, was_created = Producto.objects.get_or_create(
                        codigo_de_barras=codigo,
                        defaults={
                            "nombre_producto": nombre,
                            "tipo_de_producto": nombre_categoria,
                            "activo": True,
                            "precio_compra": precio_venta * Decimal("0.6"),
                            "precio_venta": precio_venta,
                            "categoria": categorias[nombre_categoria],
                            "sede": sede,
                            "imagen_url": (
                                "https://placehold.co/600x400/png?text=DomiPedidosX"
                            ),
                            "tiempo_preparacion": tiempo,
                        },
                    )
                    if not was_created:
                        product.nombre_producto = nombre
                        product.tipo_de_producto = nombre_categoria
                        product.activo = True
                        product.precio_compra = precio_venta * Decimal("0.6")
                        product.precio_venta = precio_venta
                        product.categoria = categorias[nombre_categoria]
                        product.sede = sede
                        product.tiempo_preparacion = tiempo
                        product.save(
                            update_fields=[
                                "nombre_producto",
                                "tipo_de_producto",
                                "activo",
                                "precio_compra",
                                "precio_venta",
                                "categoria",
                                "sede",
                                "tiempo_preparacion",
                            ]
                        )
                    productos_nuevos += int(was_created)
                    inventario, _ = Inventario.objects.get_or_create(
                        producto=product,
                        sede=sede,
                        defaults={"cantidad_disponible": 30},
                    )
                    if not inventario.activo:
                        inventario.activo = True
                        inventario.save(update_fields=["activo"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Catálogo casual activo en {sedes.count()} sedes. "
                f"Productos nuevos: {productos_nuevos}; "
                "catálogo anterior e inventarios antiguos desactivados."
            )
        )
