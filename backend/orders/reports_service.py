"""Servicios de consolidación de reportes y exportación CSV/Excel (HU-F5, HU-F7)."""

import csv
import io
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import (
    Avg,
    Count,
    DecimalField,
    ExpressionWrapper,
    F,
    Q,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers

from .models import DetallePedido, Pedido, Repartidor

DEFAULT_RANGE_DAYS = 30


def resolver_rango_fechas(
    fecha_inicio_str: str | None = None,
    fecha_fin_str: str | None = None,
) -> tuple[date, date]:
    """
    Establece el rango de fechas por defecto (últimos 30 días hasta hoy)
    cuando no se envían filtros explícitos (HU-F5).
    """
    hoy = timezone.localdate()
    try:
        fecha_fin = date.fromisoformat(fecha_fin_str) if fecha_fin_str else hoy
        fecha_inicio = (
            date.fromisoformat(fecha_inicio_str)
            if fecha_inicio_str
            else (fecha_fin - timedelta(days=DEFAULT_RANGE_DAYS - 1))
        )
    except ValueError:
        raise serializers.ValidationError(
            {"fecha": "Usa el formato YYYY-MM-DD para fecha_inicio y fecha_fin."}
        )

    if fecha_inicio > fecha_fin:
        raise serializers.ValidationError(
            {"fecha_fin": "La fecha_fin debe ser igual o posterior a fecha_inicio."}
        )
    return fecha_inicio, fecha_fin


def _limites_datetime(fecha_inicio: date, fecha_fin: date) -> tuple[datetime, datetime]:
    tz = timezone.get_current_timezone()
    inicio_dt = timezone.make_aware(datetime.combine(fecha_inicio, time.min), tz)
    fin_dt = timezone.make_aware(datetime.combine(fecha_fin, time.max), tz)
    return inicio_dt, fin_dt


def _expresion_monto_linea():
    calculado = ExpressionWrapper(
        F("cantidad") * F("precio_unitario_aplicado"),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )
    return Coalesce(F("subtotal_linea"), calculado)


def obtener_reporte_ventas(
    *,
    fecha_inicio_str: str | None = None,
    fecha_fin_str: str | None = None,
    sede_id: str | int | None = None,
    categoria_id: str | int | None = None,
    producto_id: str | int | None = None,
    solo_entregados: bool = False,
) -> dict:
    """
    HU-F5: Consolida cantidades vendidas y facturación agrupadas por producto,
    categoría, sede y período.
    """
    fecha_inicio, fecha_fin = resolver_rango_fechas(fecha_inicio_str, fecha_fin_str)
    inicio_dt, fin_dt = _limites_datetime(fecha_inicio, fecha_fin)

    qs = DetallePedido.objects.select_related(
        "pedido", "pedido__sede", "producto", "producto__categoria"
    ).filter(
        pedido__fecha_hora_pedido__range=(inicio_dt, fin_dt),
    )

    if solo_entregados:
        qs = qs.filter(pedido__estado_pedido=Pedido.Estado.ENTREGADO)
    else:
        qs = qs.exclude(pedido__estado_pedido=Pedido.Estado.CANCELADO)

    if sede_id:
        qs = qs.filter(pedido__sede_id=sede_id)
    if categoria_id:
        if str(categoria_id) == "sin_categoria":
            qs = qs.filter(producto__categoria__isnull=True)
        else:
            qs = qs.filter(producto__categoria_id=categoria_id)
    if producto_id:
        qs = qs.filter(producto_id=producto_id)

    qs = qs.annotate(
        monto_linea=_expresion_monto_linea(),
        categoria_nombre=Coalesce(
            "producto__categoria__nombre", Value("Sin categoría")
        ),
    )

    por_producto_qs = (
        qs.values(
            "producto_id",
            "producto__codigo_de_barras",
            "producto__nombre_producto",
            "producto__categoria_id",
            "categoria_nombre",
            "pedido__sede_id",
            "pedido__sede__nombre_sede",
        )
        .annotate(
            cantidad_vendida=Coalesce(Sum("cantidad"), 0),
            monto_total=Coalesce(
                Sum("monto_linea"),
                Decimal("0.00"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            pedidos_count=Count("pedido_id", distinct=True),
        )
        .order_by("-monto_total", "-cantidad_vendida", "producto__nombre_producto")
    )

    por_categoria_qs = (
        qs.values(
            "producto__categoria_id",
            "categoria_nombre",
        )
        .annotate(
            cantidad_vendida=Coalesce(Sum("cantidad"), 0),
            monto_total=Coalesce(
                Sum("monto_linea"),
                Decimal("0.00"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            productos_distintos=Count("producto_id", distinct=True),
            pedidos_count=Count("pedido_id", distinct=True),
        )
        .order_by("-monto_total", "-cantidad_vendida", "categoria_nombre")
    )

    por_sede_qs = (
        qs.values(
            "pedido__sede_id",
            "pedido__sede__nombre_sede",
        )
        .annotate(
            cantidad_vendida=Coalesce(Sum("cantidad"), 0),
            monto_total=Coalesce(
                Sum("monto_linea"),
                Decimal("0.00"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            pedidos_count=Count("pedido_id", distinct=True),
        )
        .order_by("-monto_total", "pedido__sede__nombre_sede")
    )

    por_producto = [
        {
            "producto_id": row["producto_id"],
            "codigo_de_barras": row["producto__codigo_de_barras"],
            "nombre_producto": row["producto__nombre_producto"],
            "categoria_id": row["producto__categoria_id"],
            "categoria_nombre": row["categoria_nombre"],
            "sede_id": row["pedido__sede_id"],
            "sede_nombre": row["pedido__sede__nombre_sede"],
            "cantidad_vendida": row["cantidad_vendida"],
            "monto_total": f"{row['monto_total']:.2f}",
            "pedidos_count": row["pedidos_count"],
        }
        for row in por_producto_qs
    ]

    por_categoria = [
        {
            "categoria_id": row["producto__categoria_id"],
            "categoria_nombre": row["categoria_nombre"],
            "cantidad_vendida": row["cantidad_vendida"],
            "monto_total": f"{row['monto_total']:.2f}",
            "productos_distintos": row["productos_distintos"],
            "pedidos_count": row["pedidos_count"],
        }
        for row in por_categoria_qs
    ]

    por_sede = [
        {
            "sede_id": row["pedido__sede_id"],
            "sede_nombre": row["pedido__sede__nombre_sede"],
            "cantidad_vendida": row["cantidad_vendida"],
            "monto_total": f"{row['monto_total']:.2f}",
            "pedidos_count": row["pedidos_count"],
        }
        for row in por_sede_qs
    ]

    total_unidades = sum(item["cantidad_vendida"] for item in por_categoria)
    total_facturado = sum(
        (Decimal(item["monto_total"]) for item in por_categoria),
        Decimal("0.00"),
    )

    return {
        "periodo": {
            "fecha_inicio": fecha_inicio.isoformat(),
            "fecha_fin": fecha_fin.isoformat(),
        },
        "filtros_aplicados": {
            "sede": int(sede_id) if sede_id else None,
            "categoria": categoria_id if categoria_id else None,
            "producto": int(producto_id) if producto_id else None,
            "solo_entregados": solo_entregados,
        },
        "resumen": {
            "total_unidades_vendidas": total_unidades,
            "total_facturado": f"{total_facturado:.2f}",
            "total_productos": len(por_producto),
            "total_categorias": len(por_categoria),
        },
        "por_producto": por_producto,
        "por_categoria": por_categoria,
        "por_sede": por_sede,
    }


def obtener_reporte_repartidores(
    *,
    fecha_inicio_str: str | None = None,
    fecha_fin_str: str | None = None,
    sede_id: str | int | None = None,
    repartidor_id: str | int | None = None,
) -> dict:
    """
    Consolida entregas, tarifas recaudadas y calificación promedio por repartidor
    para el período filtrado (soporte HU-F6 / HU-F7).
    """
    fecha_inicio, fecha_fin = resolver_rango_fechas(fecha_inicio_str, fecha_fin_str)
    inicio_dt, fin_dt = _limites_datetime(fecha_inicio, fecha_fin)

    repartidores_qs = Repartidor.objects.select_related("sede").all()
    if sede_id:
        repartidores_qs = repartidores_qs.filter(sede_id=sede_id)
    if repartidor_id:
        repartidores_qs = repartidores_qs.filter(pk=repartidor_id)

    filtro_fecha = Q(pedidos__fecha_hora_pedido__range=(inicio_dt, fin_dt))
    filtro_entregados = filtro_fecha & Q(
        pedidos__estado_pedido=Pedido.Estado.ENTREGADO
    )
    filtro_cancelados = filtro_fecha & Q(
        pedidos__estado_pedido=Pedido.Estado.CANCELADO
    )

    repartidores_qs = repartidores_qs.annotate(
        pedidos_asignados=Count("pedidos", filter=filtro_fecha, distinct=True),
        pedidos_entregados=Count("pedidos", filter=filtro_entregados, distinct=True),
        pedidos_cancelados=Count("pedidos", filter=filtro_cancelados, distinct=True),
        total_tarifas_domicilio=Coalesce(
            Sum("pedidos__tarifa_domicilio", filter=filtro_entregados),
            Decimal("0.00"),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ),
        calificacion_promedio=Avg(
            "pedidos__calificacion_repartidor", filter=filtro_entregados
        ),
    ).order_by("-pedidos_entregados", "nombre_repartidor", "apellido_repartidor")

    filas = [
        {
            "repartidor_id": r.id_repartidor,
            "cedula": r.cedula_repartidor,
            "nombre_completo": f"{r.nombre_repartidor} {r.apellido_repartidor}".strip(),
            "sede_id": r.sede_id,
            "sede_nombre": r.sede.nombre_sede if r.sede else "Sin sede",
            "estado_operativo": r.estado_operativo,
            "pedidos_asignados": r.pedidos_asignados,
            "pedidos_entregados": r.pedidos_entregados,
            "pedidos_cancelados": r.pedidos_cancelados,
            "total_tarifas_domicilio": f"{r.total_tarifas_domicilio:.2f}",
            "calificacion_promedio": (
                f"{r.calificacion_promedio:.2f}"
                if r.calificacion_promedio is not None
                else None
            ),
        }
        for r in repartidores_qs
    ]

    return {
        "periodo": {
            "fecha_inicio": fecha_inicio.isoformat(),
            "fecha_fin": fecha_fin.isoformat(),
        },
        "repartidores": filas,
    }


def exportar_tabla_archivo(
    *,
    nombre_base: str,
    encabezados: list[str],
    filas: list[list],
    formato: str = "csv",
    titulo_hoja: str = "Reporte",
) -> HttpResponse:
    """
    HU-F7: Genera una respuesta HTTP descargable en CSV (con BOM UTF-8 para Excel)
    o XLSX nativo (si openpyxl está instalado; si no, entrega CSV compatible).
    """
    formato_norm = (formato or "csv").strip().lower()
    if formato_norm not in {"csv", "xlsx", "excel"}:
        raise serializers.ValidationError(
            {"formato": "Formato no soportado. Usa 'csv' o 'xlsx'."}
        )

    if formato_norm in {"xlsx", "excel"}:
        try:
            import openpyxl
            from openpyxl.styles import Font

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = titulo_hoja[:31]
            ws.append(encabezados)
            for cell in ws[1]:
                cell.font = Font(bold=True)
            for fila in filas:
                ws.append(fila)

            buffer = io.BytesIO()
            wb.save(buffer)
            buffer.seek(0)

            response = HttpResponse(
                buffer.getvalue(),
                content_type=(
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                ),
            )
            response["Content-Disposition"] = (
                f'attachment; filename="{nombre_base}.xlsx"'
            )
            return response
        except ImportError:
            pass

    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(encabezados)
    for fila in filas:
        writer.writerow(fila)

    response = HttpResponse(
        buffer.getvalue(),
        content_type="text/csv; charset=utf-8",
    )
    response["Content-Disposition"] = f'attachment; filename="{nombre_base}.csv"'
    return response