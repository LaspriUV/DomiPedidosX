export default function AvisoDisponibilidad({ result, error, checking, onRetry, onAlternative, busy }) {
  if (error) return <div className="availability-notice availability-blocked" role="alert">
    <p>{error}</p><button type="button" className="secondary-button" disabled={busy} onClick={onRetry}>Revisar disponibilidad</button>
  </div>
  if (checking) return <p role="status" className="availability-notice">Verificando cobertura y capacidad…</p>
  if (!result) return null
  if (result.disponible) return <p role="status" className="availability-notice availability-ready">{result.detail}</p>
  return <div className="availability-notice availability-blocked" role={result.codigo === 'UBICACION_REQUERIDA' ? 'status' : 'alert'}>
    <p><strong>{result.detail}</strong></p>
    {result.alternativas?.length > 0 && <>
      <p>Sedes disponibles para tu ubicación. Revisa su menú antes de pedir; tu carrito actual se conserva en esta sede.</p>
      <ul>{result.alternativas.map(alternativa => <li key={alternativa.sede}>
        <button type="button" className="secondary-button" disabled={busy || !onAlternative} onClick={() => onAlternative(alternativa.sede)}>Ver menú de {alternativa.nombre_sede}</button>
      </li>)}</ul>
    </>}
    {result.codigo === 'CAPACIDAD_ALCANZADA' && !result.alternativas?.length && <p>No hay otra sede disponible para esta entrega en este momento. Conservamos tu carrito para que vuelvas a intentarlo.</p>}
    <button type="button" className="inline-link" disabled={busy} onClick={onRetry}>Revisar disponibilidad</button>
  </div>
}
