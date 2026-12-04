import { useEffect, useState } from 'react'
import { secondsLeft } from '../utils/seguimiento.js'
import '../sprint4.css'

const date = value => new Date(value).toLocaleString('es-CO', { timeZone: 'America/Bogota', dateStyle: 'short', timeStyle: 'short' })
const connectionLabels = {
  connecting: 'Conectando con la sede…', live: 'Seguimiento en vivo', ended: 'Pedido finalizado',
  retrying: 'Se interrumpió la señal. Reconectando…', offline: 'Sin conexión. Mostramos la última información recibida.',
  polling: 'Actualización periódica activa. Comprobamos tu pedido cada 5 segundos.',
}

export default function SeguimientoPedido({ tracking }) {
  const { snapshot, receivedAt, status, refresh } = tracking
  const [now, setNow] = useState(performance.now())
  useEffect(() => {
    if (!snapshot || snapshot.finalizado) return
    setNow(performance.now())
    const timer = setInterval(() => setNow(performance.now()), 1000)
    return () => clearInterval(timer)
  }, [snapshot?.finalizado, receivedAt])
  if (!snapshot) return null
  const order = snapshot.pedido
  const pickup = order.modalidad === 'mostrador'
  const canceled = order.estado_pedido === 'Cancelado'
  const states = ['Pendiente', 'Preparando', 'En Camino', 'Entregado']
  const labels = ['Pedido recibido', 'En preparación', pickup ? 'Listo para recoger' : 'En camino', pickup ? 'Recogido' : 'Entregado']
  const current = states.indexOf(order.estado_pedido)
  const seconds = secondsLeft(snapshot, Math.max(0, now - receivedAt))
  const timestamps = Object.fromEntries(snapshot.etapas.map(item => [item.estado, item.fecha]))
  return <section className="order-tracking" aria-labelledby="tracking-title">
    <div className="tracking-heading"><h2 id="tracking-title">Sigue tu pedido</h2>
      <span role="status" className={`tracking-connection connection-${status}`}>{connectionLabels[status]}</span></div>
    {['retrying', 'offline', 'polling'].includes(status) && <button className="inline-link" onClick={refresh}>Reconectar ahora</button>}
    <p className="tracking-updated">Última actualización: <time dateTime={snapshot.hora_servidor}>{date(snapshot.hora_servidor)}</time></p>
    {canceled ? <p role="status" className="tracking-canceled">Pedido cancelado{timestamps.Cancelado ? ` · ${date(timestamps.Cancelado)}` : ''}. El seguimiento ha finalizado.</p> : <>
      <ol className="tracking-timeline" aria-label="Etapas del pedido">
        {states.map((state, index) => <li key={state} className={index <= current ? 'reached' : ''} aria-current={index === current ? 'step' : undefined}>
          <span className="tracking-step" aria-hidden="true">{index < current ? '✓' : index + 1}</span>
          <strong>{labels[index]}</strong>
          {timestamps[state] ? <time dateTime={timestamps[state]}>{date(timestamps[state])}</time> : <small>{index <= current ? 'Sin hora registrada' : 'Pendiente'}</small>}
        </li>)}
      </ol>
      {!snapshot.finalizado && <div className="tracking-eta">
        {pickup && order.estado_pedido === 'En Camino' ? <strong>Tu pedido está listo para recoger.</strong> : <>
          <span>{pickup ? 'Recogida estimada' : 'Llegada estimada'}</span>
          <strong role="timer" aria-label="Tiempo restante estimado" aria-live="off">
            {seconds === null ? 'Por confirmar' : seconds === 0 ? 'La entrega está tardando más de lo estimado' : `${Math.floor(seconds / 60)} min ${String(seconds % 60).padStart(2, '0')} s`}
          </strong>
          {snapshot.eta && <p>Hora estimada: <time dateTime={snapshot.eta}>{date(snapshot.eta)}</time></p>}
          {snapshot.origen_eta === 'orientativa' && <small>Estimación orientativa según preparación y reparto. Puede cambiar cuando la sede actualice tu pedido.</small>}
          {['retrying', 'offline'].includes(status) && <small>Esta estimación corresponde a la última información recibida.</small>}
        </>}
      </div>}
    </>}
  </section>
}
