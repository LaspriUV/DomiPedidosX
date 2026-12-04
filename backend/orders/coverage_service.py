import math
from decimal import Decimal

from service_rules.models import ZonaCobertura

RADIO_TIERRA_KM = 6371.0


def calcular_distancia_km(lat1, lon1, lat2, lon2) -> float:
    """Calcula la distancia en kilómetros entre dos coordenadas usando Haversine."""
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(RADIO_TIERRA_KM * c, 3)


def validar_cobertura_direccion(sede, latitud=None, longitud=None) -> dict:
    """
    HU-E6: Determina si las coordenadas (latitud, longitud) caen dentro de alguna
    ZonaCobertura activa de la sede. Si coinciden varias zonas concéntricas,
    selecciona la de menor radio (más específica).
    """
    zonas_activas = list(
        ZonaCobertura.objects.filter(sede=sede, activa=True).order_by(
            "radio_km", "id"
        )
    )

    if not zonas_activas:
        return {
            "tiene_zonas": False,
            "en_cobertura": True,
            "zona": None,
            "distancia_km": None,
            "tarifa_domicilio": Decimal("0.00"),
            "tiempo_estimado_minutos": None,
            "mensaje": "La sede no tiene restricciones de zona configuradas.",
        }

    if latitud is None or longitud is None:
        return {
            "tiene_zonas": True,
            "en_cobertura": False,
            "zona": None,
            "distancia_km": None,
            "tarifa_domicilio": None,
            "tiempo_estimado_minutos": None,
            "mensaje": (
                "La sede requiere coordenadas (latitud y longitud) para validar "
                "si la dirección de entrega está dentro de la zona de cobertura."
            ),
        }

    zonas_coincidentes = []
    distancia_minima_global = None

    for zona in zonas_activas:
        lat_centro = getattr(zona, "latitud", getattr(zona, "latitud_centro", None))
        lon_centro = getattr(zona, "longitud", getattr(zona, "longitud_centro", None))
        if lat_centro is None or lon_centro is None:
            continue

        distancia = calcular_distancia_km(latitud, longitud, lat_centro, lon_centro)
        if distancia_minima_global is None or distancia < distancia_minima_global:
            distancia_minima_global = distancia

        if distancia <= float(zona.radio_km):
            zonas_coincidentes.append((zona, distancia))

    if not zonas_coincidentes:
        return {
            "tiene_zonas": True,
            "en_cobertura": False,
            "zona": None,
            "distancia_km": distancia_minima_global,
            "tarifa_domicilio": None,
            "tiempo_estimado_minutos": None,
            "mensaje": (
                f"La dirección está fuera de la zona de cobertura de {sede.nombre_sede} "
                f"(distancia mínima a una zona: {distancia_minima_global} km)."
            ),
        }

    zona_elegida, distancia_elegida = zonas_coincidentes[0]
    tarifa = getattr(zona_elegida, "tarifa_domicilio", Decimal("0.00"))
    tiempo_estimado = getattr(zona_elegida, "tiempo_estimado_minutos", None)

    return {
        "tiene_zonas": True,
        "en_cobertura": True,
        "zona": zona_elegida,
        "distancia_km": distancia_elegida,
        "tarifa_domicilio": tarifa,
        "tiempo_estimado_minutos": tiempo_estimado,
        "mensaje": (
            f"Dirección dentro de cobertura: {zona_elegida.nombre} "
            f"({distancia_elegida} km)."
        ),
    }