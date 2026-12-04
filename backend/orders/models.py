from datetime import datetime

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from decimal import Decimal


def dias_atencion_por_defecto():
    return [2, 3, 4, 5, 6]


class Departamento(models.Model):
    id_departamento = models.AutoField(primary_key=True)
    nombre_departamento = models.CharField(max_length=50, unique=True)

    class Meta:
        db_table = "departamentos"


class Ciudad(models.Model):
    id_ciudad = models.BigAutoField(primary_key=True)
    nombre_ciudad = models.CharField(max_length=50, unique=True)
    departamento = models.ForeignKey(
        Departamento,
        db_column="id_departamento",
        on_delete=models.PROTECT,
        related_name="ciudades",
    )

    class Meta:
        db_table = "ciudad"


class Cliente(models.Model):
    id_cliente = models.BigAutoField(primary_key=True)
    tipo_documento = models.CharField(
        max_length=5,
        choices=(("CC", "CC"), ("CE", "CE"), ("NIT", "NIT"), ("TI", "TI")),
    )
    numero_documento = models.CharField(max_length=20)
    nombres = models.CharField(max_length=50)
    apellidos = models.CharField(max_length=50)
    telefono_cliente = models.CharField(max_length=15, blank=True)
    extension_telefonica = models.CharField(max_length=10, blank=True)
    correo_cliente = models.EmailField(max_length=100, unique=True)
    direccion_residencia = models.CharField(max_length=150, blank=True)
    referencia_direccion = models.CharField(max_length=150, blank=True)
    latitud = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )
    longitud = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )
    fecha_nacimiento = models.DateField()

    class Meta:
        db_table = "cliente"
        constraints = [
            models.UniqueConstraint(
                fields=("tipo_documento", "numero_documento"),
                name="uq_documento_cliente",
            )
        ]

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}".strip()


class CredencialCliente(models.Model):
    cliente = models.OneToOneField(
        Cliente, on_delete=models.CASCADE, related_name="credencial"
    )
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cliente_credencial",
    )

    class Meta:
        db_table = "cliente_credencial"


class Sede(models.Model):
    id_sede = models.AutoField(primary_key=True)
    nombre_sede = models.CharField(max_length=50)
    barrio_sede = models.CharField(max_length=50)
    ciudad = models.ForeignKey(
        Ciudad, db_column="id_ciudad", on_delete=models.PROTECT, related_name="sedes"
    )
    direccion = models.CharField(max_length=100, unique=True)
    activa = models.BooleanField(default=True)
    dias_atencion = models.JSONField(default=dias_atencion_por_defecto)
    horario_atencion_apertura = models.TimeField()
    horario_atencion_cierre = models.TimeField()

    class Meta:
        db_table = "sedes"

    def esta_en_horario(self, momento=None) -> bool:
        if not self.activa:
            return False

        if momento is None:
            fecha_hora = timezone.localtime()
        elif isinstance(momento, datetime):
            fecha_hora = (
                timezone.localtime(momento)
                if timezone.is_aware(momento)
                else momento
            )
        else:
            fecha_hora = None

        hora_actual = fecha_hora.time() if fecha_hora else momento
        dia_semana = fecha_hora.weekday() if fecha_hora else None

        apertura = self.horario_atencion_apertura
        cierre = self.horario_atencion_cierre
        dias = set(self.dias_atencion)
        if apertura <= cierre:
            return (
                (dia_semana is None or dia_semana in dias)
                and apertura <= hora_actual < cierre
            )
        return (
            (dia_semana is None or dia_semana in dias)
            and hora_actual >= apertura
        ) or (
            (dia_semana is None or (dia_semana - 1) % 7 in dias)
            and hora_actual < cierre
        )


class Categoria(models.Model):
    nombre = models.CharField(max_length=50)
    descripcion = models.CharField(max_length=500, blank=True, null=True)
    # NULL conserva categorías antiguas aún pendientes de asignación.
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, null=True, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "categorias"
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=("sede", "nombre"), name="uq_categoria_sede_nombre"
            )
        ]

    def __str__(self):
        return self.nombre


class PerfilTrabajador(models.Model):
    class Rol(models.TextChoices):
        OPERADOR = "operador_sede", "Operador de sede"
        COCINA = "cocina", "Cocina"
        REPARTIDOR = "repartidor", "Repartidor"
        ADMINISTRADOR = "administrador", "Administrador"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil_trabajador",
    )
    rol = models.CharField(max_length=20, choices=Rol.choices)
    sede = models.ForeignKey(
        Sede,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="trabajadores",
    )
    telefono = models.CharField(max_length=20, blank=True)

    class Meta:
        db_table = "perfil_trabajador"


class PerfilPersonal(models.Model):
    """Asignación mínima para integrar HU-A9 con la gestión de menú."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil_personal",
    )
    rol = models.CharField(
        max_length=20,
        choices=[
            ("operator", "Operador"),
            ("kitchen", "Cocina"),
            ("courier", "Repartidor"),
        ],
    )
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT)

    class Meta:
        db_table = "perfil_personal"


class Producto(models.Model):
    id_producto = models.AutoField(primary_key=True)
    codigo_de_barras = models.CharField(max_length=30, unique=True)
    nombre_producto = models.CharField(max_length=80)
    tipo_de_producto = models.CharField(max_length=50)
    activo = models.BooleanField(default=True)
    precio_compra = models.DecimalField(max_digits=12, decimal_places=2)
    precio_venta = models.DecimalField(max_digits=12, decimal_places=2)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="productos",
    )
    sede = models.ForeignKey(
        Sede, on_delete=models.PROTECT, null=True, blank=True, related_name="productos"
    )
    imagen_url = models.URLField(max_length=500, blank=True)
    tiempo_preparacion = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        db_table = "productos"


class Inventario(models.Model):
    id_inventario = models.AutoField(primary_key=True)
    producto = models.ForeignKey(
        Producto,
        db_column="id_producto",
        on_delete=models.PROTECT,
        related_name="inventarios",
    )
    sede = models.ForeignKey(Sede, db_column="id_sede", on_delete=models.PROTECT)
    cantidad_disponible = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=10)
    stock_maximo = models.IntegerField(default=1000)
    activo = models.BooleanField(default=True)
    actualizado_en = models.DateTimeField(null=True, blank=True, editable=False)

    def save(self, *args, **kwargs):
        self.actualizado_en = timezone.now()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"actualizado_en"}
        return super().save(*args, **kwargs)

    class Meta:
        db_table = "inventario"
        constraints = [
            models.UniqueConstraint(
                fields=("producto", "sede"), name="uq_inventario_producto_sede"
            )
        ]

    @property
    def esta_agotado(self) -> bool:
        return self.cantidad_disponible <= 0

    @property
    def stock_bajo(self) -> bool:
        return self.cantidad_disponible <= self.stock_minimo

    @property
    def nivel_alerta(self):
        if self.cantidad_disponible <= 0:
            return "agotado"
        if self.cantidad_disponible <= self.stock_minimo:
            return "stock_bajo"
        return None


class Empleado(models.Model):
    id_empleado = models.AutoField(primary_key=True)
    cedula_empleado = models.CharField(max_length=20, unique=True)
    nombre_empleado = models.CharField(max_length=50)
    apellido_empleado = models.CharField(max_length=50)
    fecha_nacimiento = models.DateField()
    cargo = models.CharField(max_length=30)
    salario = models.DecimalField(max_digits=12, decimal_places=2)
    fecha_contrato = models.DateField(auto_now_add=True)
    telefono_empleado = models.CharField(max_length=15, blank=True)
    correo_empleado = models.EmailField(max_length=100, unique=True, null=True)
    sede = models.ForeignKey(
        Sede, db_column="id_sede", on_delete=models.PROTECT, related_name="empleados"
    )

    class Meta:
        db_table = "empleados"


class CredencialEmpleado(models.Model):
    empleado = models.OneToOneField(
        Empleado, on_delete=models.CASCADE, related_name="credencial"
    )
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="empleado_credencial",
    )

    class Meta:
        db_table = "empleado_credencial"


class Administrador(models.Model):
    id_administrador = models.AutoField(primary_key=True)
    cedula_administrador = models.CharField(max_length=20, unique=True)
    nombre_administrador = models.CharField(max_length=50)
    apellido_administrador = models.CharField(max_length=50)
    fecha_nacimiento = models.DateField()
    cargo = models.CharField(max_length=30)
    salario = models.DecimalField(max_digits=12, decimal_places=2)
    fecha_contrato = models.DateField(auto_now_add=True)
    telefono_administrador = models.CharField(max_length=15, blank=True)
    correo_administrador = models.EmailField(max_length=100, unique=True, null=True)
    sede = models.ForeignKey(
        Sede,
        db_column="id_sede",
        on_delete=models.PROTECT,
        related_name="administradores",
    )

    class Meta:
        db_table = "administrador"


class Repartidor(models.Model):
    class EstadoOperativo(models.TextChoices):
        DISPONIBLE = "Disponible", "Disponible"
        OCUPADO = "Ocupado", "Ocupado"
        INACTIVO = "Inactivo", "Inactivo"

    id_repartidor = models.AutoField(primary_key=True)
    cedula_repartidor = models.CharField(max_length=20, unique=True)
    nombre_repartidor = models.CharField(max_length=50)
    apellido_repartidor = models.CharField(max_length=50)
    telefono_repartidor = models.CharField(max_length=20, unique=True)
    tipo_vehiculo = models.CharField(max_length=30)
    placa_vehiculo = models.CharField(max_length=15)
    estado_operativo = models.CharField(
        max_length=20,
        choices=EstadoOperativo.choices,
        default=EstadoOperativo.INACTIVO,
    )
    ultima_actualizacion_gps = models.DateTimeField(null=True, blank=True)
    sede = models.ForeignKey(
        Sede,
        db_column="id_sede",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="repartidores",
    )
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="perfil_repartidor",
    )
    latitud = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitud = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )

    class Meta:
        db_table = "repartidor"


class Pedido(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "Pendiente", "Pendiente"
        PREPARANDO = "Preparando", "Preparando"
        EN_CAMINO = "En Camino", "En Camino"
        ENTREGADO = "Entregado", "Entregado"
        CANCELADO = "Cancelado", "Cancelado"

    id_pedido = models.AutoField(primary_key=True)
    cliente = models.ForeignKey(
        Cliente, db_column="id_cliente", on_delete=models.PROTECT, related_name="pedidos"
    )
    sede = models.ForeignKey(
        Sede, db_column="id_sede", on_delete=models.PROTECT, related_name="pedidos"
    )
    repartidor = models.ForeignKey(
        Repartidor,
        db_column="id_repartidor",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pedidos",
    )
    estado_pedido = models.CharField(
        max_length=30,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )
    direccion_entrega = models.CharField(max_length=150)
    notas_cliente = models.TextField(blank=True)
    calificacion_repartidor = models.PositiveSmallIntegerField(null=True, blank=True)
    observacion_repartidor = models.CharField(max_length=500, blank=True)
    fecha_hora_pedido = models.DateTimeField(auto_now_add=True)
    tiempo_estimado_entrega = models.DateTimeField(null=True, blank=True)

    latitud_entrega = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitud_entrega = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    zona_cobertura = models.ForeignKey(
        "service_rules.ZonaCobertura",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pedidos",
    )
    tarifa_domicilio = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    tiempo_estimado_minutos = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "pedido"
        ordering = ["-fecha_hora_pedido"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(calificacion_repartidor__isnull=True)
                    | Q(calificacion_repartidor__gte=1, calificacion_repartidor__lte=5)
                ),
                name="pedido_calificacion_repartidor_1_5",
            )
        ]


class DetallePedido(models.Model):
    id_linea = models.AutoField(primary_key=True)
    pedido = models.ForeignKey(
        Pedido, db_column="id_pedido", on_delete=models.CASCADE, related_name="detalles"
    )
    producto = models.ForeignKey(
        Producto, db_column="id_producto", on_delete=models.PROTECT
    )
    cantidad = models.PositiveIntegerField()
    precio_unitario_aplicado = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal_linea = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    iva_aplicado = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )

    class Meta:
        db_table = "detalle_pedido"
        constraints = [
            models.UniqueConstraint(
                fields=("pedido", "producto"), name="uq_detalle_pedido_producto"
            )
        ]


class Factura(models.Model):
    id_factura = models.AutoField(primary_key=True)
    numero_factura_oficial = models.CharField(max_length=50, unique=True)
    pedido = models.OneToOneField(
        Pedido, db_column="id_pedido", on_delete=models.PROTECT, related_name="factura"
    )
    empleado = models.ForeignKey(
        Empleado, db_column="id_empleado", on_delete=models.PROTECT
    )
    fecha_emision = models.DateTimeField(auto_now_add=True)
    forma_pago = models.CharField(max_length=20)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_iva = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_descuento = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    valor_pagado = models.DecimalField(max_digits=12, decimal_places=2)
    total_factura = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    cambio_devuelto = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )

    class Meta:
        db_table = "factura"


class AuditoriaPersonal(models.Model):
    administrador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="auditorias_personal_realizadas",
    )
    usuario_afectado = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="auditorias_personal_recibidas",
    )
    estado_anterior = models.BooleanField()
    estado_nuevo = models.BooleanField()
    motivo = models.CharField(max_length=255, blank=True, default="")
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "auditoria_personal"
        ordering = ["-fecha_hora"]

    def __str__(self):
        accion = "activó" if self.estado_nuevo else "desactivó"
        return f"{self.administrador} {accion} a {self.usuario_afectado}"


class Carrito(models.Model):
    """Carrito de compras persistente por cliente y sede (HU-C2)."""

    cliente = models.OneToOneField(
        Cliente, on_delete=models.CASCADE, related_name="carrito"
    )
    sede = models.ForeignKey(
        Sede,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carritos",
    )
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "carrito"

    def __str__(self):
        return f"Carrito de {self.cliente.nombre_completo}"


class ItemCarrito(models.Model):
    """Línea de producto dentro del carrito de compras (HU-C2)."""

    carrito = models.ForeignKey(
        Carrito, on_delete=models.CASCADE, related_name="items"
    )
    producto = models.ForeignKey(
        Producto, on_delete=models.PROTECT, related_name="items_carrito"
    )
    cantidad = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "item_carrito"
        constraints = [
            models.UniqueConstraint(
                fields=("carrito", "producto"), name="uq_carrito_producto"
            )
        ]

    def __str__(self):
        return f"{self.producto.nombre_producto} x {self.cantidad}"


class HistorialEstadoPedido(models.Model):
    pedido = models.ForeignKey(
        Pedido,
        db_column="id_pedido",
        on_delete=models.CASCADE,
        related_name="historial_estados",
    )
    estado_anterior = models.CharField(
        max_length=30,
        choices=Pedido.Estado.choices,
    )
    estado_nuevo = models.CharField(
        max_length=30,
        choices=Pedido.Estado.choices,
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cambios_estado_pedidos",
    )
    rol_usuario = models.CharField(max_length=20)
    fecha_hora = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "historial_estado_pedido"
        ordering = ["fecha_hora", "id"]
        indexes = [
            models.Index(
                fields=["pedido", "fecha_hora"],
                name="idx_hist_pedido_fecha",
            ),
        ]

    def __str__(self):
        return (
            f"Pedido #{self.pedido_id}: "
            f"{self.estado_anterior} -> {self.estado_nuevo}"
        )


class Notificacion(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificaciones",
    )
    pedido = models.ForeignKey(
        Pedido,
        db_column="id_pedido",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notificaciones",
    )
    tipo = models.CharField(max_length=30, default="asignacion_pedido")
    titulo = models.CharField(max_length=120)
    mensaje = models.TextField()
    leida = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notificacion"
        ordering = ["-creada_en"]


class TopeCapacidadSede(models.Model):
    """Configuración de topes de pedidos simultáneos por sede y franja horaria (HU-E1)."""

    sede = models.ForeignKey(
        Sede,
        db_column="id_sede",
        on_delete=models.CASCADE,
        related_name="topes_capacidad",
    )
    nombre_franja = models.CharField(max_length=60)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    max_pedidos_simultaneos = models.PositiveIntegerField()
    umbral_alerta_porcentaje = models.PositiveSmallIntegerField(default=80)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tope_capacidad_sede"
        ordering = ["sede_id", "hora_inicio"]
        constraints = [
            models.UniqueConstraint(
                fields=("sede", "hora_inicio", "hora_fin"),
                name="uq_tope_sede_franja",
            )
        ]

    def contiene_hora(self, hora) -> bool:
        return self.hora_inicio <= hora < self.hora_fin

    def __str__(self):
        return (
            f"{self.sede.nombre_sede} - {self.nombre_franja} "
            f"({self.hora_inicio:%H:%M}-{self.hora_fin:%H:%M}, max {self.max_pedidos_simultaneos})"
        )

class Promocion(models.Model):
    """Promociones y combos con vigencia y cupo máximo diario (HU-B16, HU-E10)."""

    class TipoEstrategia(models.TextChoices):
        PROMOCION = "promocion", "Promoción"
        COMBO = "combo", "Combo"

    class TipoDescuento(models.TextChoices):
        PORCENTAJE = "porcentaje", "Porcentaje"
        MONTO_FIJO = "monto_fijo", "Monto fijo"
        PRECIO_COMBO = "precio_combo", "Precio fijo de combo"

    nombre = models.CharField(max_length=120)
    codigo = models.CharField(max_length=40, unique=True)
    descripcion = models.TextField(blank=True)
    tipo_estrategia = models.CharField(
        max_length=20,
        choices=TipoEstrategia.choices,
        default=TipoEstrategia.PROMOCION,
    )
    tipo_descuento = models.CharField(
        max_length=20,
        choices=TipoDescuento.choices,
        default=TipoDescuento.PORCENTAJE,
    )
    valor_descuento = models.DecimalField(max_digits=12, decimal_places=2)
    acumulable = models.BooleanField(default=False)
    sede = models.ForeignKey(
        Sede,
        db_column="id_sede",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="promociones",
    )
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    cupo_maximo_diario = models.PositiveIntegerField()
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "promocion"
        ordering = ["-creado_en", "nombre"]

    def esta_vigente(self, fecha=None) -> bool:
        fecha_ref = fecha or timezone.localdate()
        return self.activo and self.fecha_inicio <= fecha_ref <= self.fecha_fin

    def __str__(self):
        return f"[{self.get_tipo_estrategia_display()}] {self.codigo} - {self.nombre}"


class PromocionProducto(models.Model):
    """Productos y cantidades que integran un combo (HU-B16)."""

    promocion = models.ForeignKey(
        Promocion,
        on_delete=models.CASCADE,
        related_name="productos_combo",
    )
    producto = models.ForeignKey(
        Producto,
        db_column="id_producto",
        on_delete=models.PROTECT,
        related_name="combos_asociados",
    )
    cantidad = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "promocion_producto"
        constraints = [
            models.UniqueConstraint(
                fields=("promocion", "producto"),
                name="uq_promocion_producto",
            )
        ]

    def __str__(self):
        return f"{self.promocion.codigo}: {self.cantidad}x {self.producto.nombre_producto}"

class UsoPromocion(models.Model):
    """Registro de usos diarios de promociones para controlar el cupo diario (HU-E10)."""

    promocion = models.ForeignKey(
        Promocion,
        on_delete=models.CASCADE,
        related_name="usos",
    )
    pedido = models.OneToOneField(
        Pedido,
        db_column="id_pedido",
        on_delete=models.CASCADE,
        related_name="uso_promocion",
    )
    cliente = models.ForeignKey(
        Cliente,
        db_column="id_cliente",
        on_delete=models.PROTECT,
        related_name="usos_promociones",
    )
    fecha_uso = models.DateField(default=timezone.localdate)
    descuento_aplicado = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "uso_promocion"
        ordering = ["-creado_en"]
        indexes = [
            models.Index(
                fields=["promocion", "fecha_uso"],
                name="idx_uso_promo_fecha",
            )
        ]

    def __str__(self):
        return f"{self.promocion.codigo} en Pedido #{self.pedido_id} ({self.fecha_uso})"


