"""Endpoints de reportes de ventas y exportación CSV/Excel (HU-F5, HU-F7)."""

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .coverage_views import EsAdministradorSede
from .reports_service import (
    exportar_tabla_archivo,
    obtener_reporte_repartidores,
    obtener_reporte_ventas,
)


class SalesReportView(APIView):
    """HU-F5: Reporte consolidado de ventas por producto, categoría, sede y período."""

    permission_classes = [permissions.IsAuthenticated, EsAdministradorSede]

    def get(self, request):
        solo_entregados = request.query_params.get("solo_entregados") in {
            "1",
            "true",
            "yes",
        }
        data = obtener_reporte_ventas(
            fecha_inicio_str=request.query_params.get("fecha_inicio"),
            fecha_fin_str=request.query_params.get("fecha_fin"),
            sede_id=request.query_params.get("sede"),
            categoria_id=request.query_params.get("categoria"),
            producto_id=request.query_params.get("producto"),
            solo_entregados=solo_entregados,
        )
        return Response(data, status=status.HTTP_200_OK)


class SalesReportExportView(APIView):
    """HU-F7: Descarga el reporte de ventas filtrado en CSV o Excel (.xlsx)."""

    permission_classes = [permissions.IsAuthenticated, EsAdministradorSede]

    def get(self, request):
        solo_entregados = request.query_params.get("solo_entregados") in {
            "1",
            "true",
            "yes",
        }
        agrupacion = (
            request.query_params.get("agrupacion") or "producto"
        ).strip().lower()
        formato = request.query_params.get("formato") or "csv"

        reporte = obtener_reporte_ventas(
            fecha_inicio_str=request.query_params.get("fecha_inicio"),
            fecha_fin_str=request.query_params.get("fecha_fin"),
            sede_id=request.query_params.get("sede"),
            categoria_id=request.query_params.get("categoria"),
            producto_id=request.query_params.get("producto"),
            solo_entregados=solo_entregados,
        )
        periodo = reporte["periodo"]
        sufijo = f"{periodo['fecha_inicio']}_a_{periodo['fecha_fin']}"

        if agrupacion == "categoria":
            encabezados = [
                "Categoría",
                "Productos distintos",
                "Pedidos",
                "Cantidad vendida",
                "Monto total",
            ]
            filas = [
                [
                    row["categoria_nombre"],
                    row["productos_distintos"],
                    row["pedidos_count"],
                    row["cantidad_vendida"],
                    row["monto_total"],
                ]
                for row in reporte["por_categoria"]
            ]
            nombre_base = f"reporte_ventas_categorias_{sufijo}"
        else:
            encabezados = [
                "Sede",
                "Categoría",
                "Código producto",
                "Producto",
                "Pedidos",
                "Cantidad vendida",
                "Monto total",
            ]
            filas = [
                [
                    row["sede_nombre"],
                    row["categoria_nombre"],
                    row["codigo_de_barras"],
                    row["nombre_producto"],
                    row["pedidos_count"],
                    row["cantidad_vendida"],
                    row["monto_total"],
                ]
                for row in reporte["por_producto"]
            ]
            nombre_base = f"reporte_ventas_productos_{sufijo}"

        return exportar_tabla_archivo(
            nombre_base=nombre_base,
            encabezados=encabezados,
            filas=filas,
            formato=formato,
            titulo_hoja="Reporte Ventas",
        )


class CourierReportExportView(APIView):
    """HU-F7: Descarga el reporte de repartidores filtrado en CSV o Excel (.xlsx)."""

    permission_classes = [permissions.IsAuthenticated, EsAdministradorSede]

    def get(self, request):
        formato = request.query_params.get("formato") or "csv"
        reporte = obtener_reporte_repartidores(
            fecha_inicio_str=request.query_params.get("fecha_inicio"),
            fecha_fin_str=request.query_params.get("fecha_fin"),
            sede_id=request.query_params.get("sede"),
            repartidor_id=request.query_params.get("repartidor"),
        )
        periodo = reporte["periodo"]
        sufijo = f"{periodo['fecha_inicio']}_a_{periodo['fecha_fin']}"

        encabezados = [
            "ID Repartidor",
            "Cédula",
            "Repartidor",
            "Sede",
            "Estado operativo",
            "Pedidos asignados",
            "Pedidos entregados",
            "Pedidos cancelados",
            "Tarifas domicilio",
            "Calificación promedio",
        ]
        filas = [
            [
                row["repartidor_id"],
                row["cedula"],
                row["nombre_completo"],
                row["sede_nombre"],
                row["estado_operativo"],
                row["pedidos_asignados"],
                row["pedidos_entregados"],
                row["pedidos_cancelados"],
                row["total_tarifas_domicilio"],
                row["calificacion_promedio"] or "Sin calificaciones",
            ]
            for row in reporte["repartidores"]
        ]

        return exportar_tabla_archivo(
            nombre_base=f"reporte_repartidores_{sufijo}",
            encabezados=encabezados,
            filas=filas,
            formato=formato,
            titulo_hoja="Reporte Repartidores",
        )