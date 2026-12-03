import React from "react";

export default function AlertaCapacidadOperador({
  capacidad,
  alertas = [],
  onDescartarAlerta,
}) {
  if (!capacidad?.tiene_tope || !capacidad?.alerta_umbral) {
    return null;
  }

  const esCritica = Boolean(capacidad.bloqueada);
  const porcentaje = Math.min(capacidad.porcentaje_ocupacion ?? 0, 100);

  const estilosContenedor = esCritica
    ? "border-red-300 bg-red-50 text-red-900"
    : "border-amber-300 bg-amber-50 text-amber-900";

  const estilosBarra = esCritica ? "bg-red-600" : "bg-amber-500";
  const estilosBadge = esCritica
    ? "bg-red-100 text-red-800 border-red-200"
    : "bg-amber-100 text-amber-800 border-amber-200";

  return (
    <div
      role="alert"
      className={`mb-5 rounded-xl border p-4 shadow-sm transition-all ${estilosContenedor}`}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${estilosBadge}`}
            >
              {esCritica ? "Límite alcanzado" : "Alerta de capacidad"}
            </span>
            <h3 className="text-sm font-bold sm:text-base">
              {esCritica
                ? `Sede saturada: ${capacidad.pedidos_activos}/${capacidad.max_pedidos_simultaneos} pedidos activos`
                : `Ocupación al ${capacidad.porcentaje_ocupacion}% en franja ${capacidad.franja?.nombre_franja}`}
            </h3>
          </div>

          <p className="text-xs opacity-90 sm:text-sm">
            Pedidos simultáneos:{" "}
            <strong>
              {capacidad.pedidos_activos} de {capacidad.max_pedidos_simultaneos}
            </strong>{" "}
            (umbral de alerta: {capacidad.umbral_alerta_porcentaje}%).{" "}
            {esCritica
              ? "Nuevos pedidos web se están desviando o bloqueando hasta liberar cocina/reparto."
              : "Prioriza el despacho en cocina y asignación de repartidores para evitar bloqueo."}
          </p>

          {/* Barra de ocupación */}
          <div className="pt-1">
            <div className="h-2 w-full max-w-md overflow-hidden rounded-full bg-white/80">
              <div
                className={`h-full transition-all duration-300 ${estilosBarra}`}
                style={{ width: `${porcentaje}%` }}
              />
            </div>
          </div>
        </div>

        {alertas.length > 0 && onDescartarAlerta && (
          <button
            type="button"
            onClick={() => onDescartarAlerta(alertas[0].id)}
            className="self-start rounded-lg border border-current/20 bg-white/70 px-3 py-1.5 text-xs font-medium hover:bg-white"
          >
            Marcar alerta como vista
          </button>
        )}
      </div>
    </div>
  );
}