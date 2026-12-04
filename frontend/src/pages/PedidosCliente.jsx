import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import DialogoPedido from '../components/DialogoPedido.jsx'
import { importeLinea } from '../utils/carrito.js'
import { money } from '../utils/productos.js'
import '../pedidos-cliente.css'
import SeguimientoPedido from '../components/SeguimientoPedido.jsx'
import useSeguimientoPedido from '../hooks/useSeguimientoPedido.js'

const estadoVisible = estado => estado === 'Pendiente' ? 'Recibido' : estado
const fechaPedido = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short' })
const importe = linea => Number(linea.subtotal_linea ?? importeLinea(linea.precio_unitario_aplicado, linea.cantidad))
const totalPedido = pedido => pedido.detalles.reduce((sum, line) => sum + Math.round(importe(line) * 100), 0) / 100

export default function PedidosCliente({ orderId, navigate }) {
  const [listData, setData] = useState(null)
  const tracking = useSeguimientoPedido(orderId)
  const [actionPatch, setActionPatch] = useState({})
  const data = orderId ? tracking.snapshot ? { ...tracking.snapshot.pedido, ...actionPatch } : null : listData
  useEffect(() => { setActionPatch({}) }, [tracking.snapshot?.revision])
  const [loadError, setLoadError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [calificacion, setCalificacion] = useState(0)
  const [observacion, setObservacion] = useState('')
  const [enviandoCalificacion, setEnviandoCalificacion] = useState(false)
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const submitting = useRef(false)
  const endpoint = orderId ? `/orders/${orderId}/` : '/orders/'

  useEffect(() => {
    if (confirming || orderId) return
    const controller = new AbortController()
    let timer
    async function load() {
      try {
        const result = await api(endpoint, { signal: controller.signal })
        if (controller.signal.aborted) return
        setData(result)
        setLoadError('')
      } catch (error) {
        if (controller.signal.aborted) return
        setLoadError(error.message)
        if (error.status === 404 || error.status === 403) {
          setData(null)
          return
        }
      }
      timer = setTimeout(load, 15000)
    }
    load()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [endpoint, attempt, confirming])

  async function cancelOrder() {
    if (submitting.current || data?.estado_pedido !== 'Pendiente') return
    submitting.current = true
    setBusy(true)
    try {
      await api(`${endpoint}cancel/`, { method: 'POST' })
      setActionPatch({ estado_pedido: 'Cancelado' })
      setNotice('Tu pedido ha sido cancelado.')
    } catch (error) {
      setActionError(error.message)
    } finally {
      submitting.current = false
      setBusy(false)
      // Al cerrar el diálogo volvemos a leer el estado, incluso si cocina se adelantó.
      setConfirming(false)
      tracking.refresh()
    }
  }

  async function submitCourierFeedback(event) {
    event.preventDefault()
    if (enviandoCalificacion || !data?.puede_calificar_repartidor || !calificacion) return

    setEnviandoCalificacion(true)
    setActionError('')
    setNotice('')
    try {
      const resultado = await api(`/orders/${data.id_pedido}/calificar-repartidor/`, {
        method: 'POST',
        body: JSON.stringify({
          calificacion_repartidor: calificacion,
          observacion_repartidor: observacion.trim(),
        }),
      })
      setActionPatch({ ...resultado, puede_calificar_repartidor: false })
      tracking.refresh()
      setNotice('Gracias por compartir tu opinión sobre la entrega.')
    } catch (error) {
      setActionError(error.message)
    } finally {
      setEnviandoCalificacion(false)
    }
  }

  return <main className="customer-orders">
    <nav aria-label="Navegación de pedidos">
      <button className="secondary-button" onClick={() => navigate('/menu')}>Volver al menú</button>
      {orderId && <button className="secondary-button" onClick={() => navigate('/mis-pedidos')}>Mis pedidos</button>}
    </nav>
    <h1>{orderId ? `Pedido #${orderId}` : 'Mis pedidos'}</h1>
    {notice && <p role="status" className="order-notice">{notice}</p>}
    {actionError && <p role="alert" className="error-message">{actionError}</p>}
    {loadError && <div role="alert" className="error-message">{loadError} <button className="secondary-button" onClick={() => setAttempt(n => n + 1)}>Reintentar</button></div>}
    {orderId && tracking.error && !tracking.snapshot && <div role="alert" className="error-message">{tracking.error} <button className="secondary-button" onClick={tracking.refresh}>Reintentar seguimiento</button></div>}
    {orderId && !data && tracking.status === 'offline' && <p role="status">Sin conexión. Conéctate a internet para consultar el seguimiento. <button className="secondary-button" onClick={tracking.refresh}>Reconectar ahora</button></p>}
    {data === null && !loadError && !tracking.error && tracking.status !== 'offline' && <p role="status">Consultando tus pedidos…</p>}
    {!orderId && data && (data.length ?
      <ul className="customer-orders-list">{data.map(order =>
        <li key={order.id_pedido} className="customer-order-card">
          <div><h2>Pedido #{order.id_pedido}</h2><time dateTime={order.fecha_hora_pedido}>{fechaPedido.format(new Date(order.fecha_hora_pedido))}</time></div>
          <span className="order-state">{estadoVisible(order.estado_pedido)}</span>
          <strong>{money(totalPedido(order))}</strong>
          <button className="secondary-button" aria-label={`Ver detalle del pedido ${order.id_pedido}`} onClick={() => navigate(`/mis-pedidos/${order.id_pedido}`)}>Ver detalle</button>
        </li>
      )}</ul> : <p className="order-detail">Aún no tienes pedidos. Puedes crear el primero desde el menú.</p>)}
    {orderId && data && <section className="order-detail" aria-label="Detalle del pedido">
      <div className="order-detail-metadata"><span className="order-state">{estadoVisible(data.estado_pedido)}</span><time dateTime={data.fecha_hora_pedido}>{fechaPedido.format(new Date(data.fecha_hora_pedido))}</time></div>
      <SeguimientoPedido tracking={tracking} />
      <h2>Productos</h2>
      <ul className="review-lines">{data.detalles.map(line =>
        <li key={line.id_linea}><span>{line.cantidad} × {line.nombre_producto || `Producto #${line.producto}`}</span><strong>{money(importe(line))}</strong></li>
      )}</ul>
      <dl className="order-prices">
        <div><dt>Subtotal</dt><dd>{money(totalPedido(data))}</dd></div>
        {data.modalidad !== 'mostrador' && <div><dt>Domicilio incluido</dt><dd>{money(0)}</dd></div>}
        <div className="order-total"><dt>Total</dt><dd>{money(totalPedido(data))}</dd></div>
      </dl>
      {data.modalidad === 'mostrador' && <p><strong>Entrega</strong><br />Recogida en mostrador</p>}
      {data.direccion_entrega && <p><strong>Entrega</strong><br />{data.direccion_entrega}</p>}
      {data.metodo_pago && <p><strong>Medio de pago</strong><br />{data.metodo_pago}</p>}
      {data.notas_cliente && <p className="order-notes"><strong>Indicaciones</strong><br />{data.notas_cliente}</p>}
      {data.calificacion_repartidor != null ? (
        <section className="courier-feedback-result" aria-label="Calificación del servicio de entrega">
          <h2>Calificación del servicio de entrega</h2>
          <p aria-label={`${data.calificacion_repartidor} de 5 estrellas`}>
            {'★'.repeat(data.calificacion_repartidor)}{'☆'.repeat(5 - data.calificacion_repartidor)}
            {' '} {data.calificacion_repartidor} de 5 estrellas
          </p>
          {data.observacion_repartidor && (
            <p className="order-notes">
              <strong>Observaciones enviadas</strong><br />{data.observacion_repartidor}
            </p>
          )}
        </section>
      ) : data.puede_calificar_repartidor && (
        <form
          className="courier-feedback-form"
          aria-label="Calificar servicio del repartidor"
          onSubmit={submitCourierFeedback}
        >
          <h2>Califica el servicio del repartidor</h2>
          <p>Tu opinión quedará asociada a este pedido.</p>
          <div className="courier-rating-stars" role="group" aria-label="Puntuación del repartidor">
            {[1, 2, 3, 4, 5].map(value => (
              <button
                key={value}
                className={calificacion >= value ? 'courier-rating-star selected' : 'courier-rating-star'}
                type="button"
                aria-label={`${value} ${value === 1 ? 'estrella' : 'estrellas'}`}
                aria-pressed={calificacion === value}
                onClick={() => setCalificacion(value)}
              >
                ★
              </button>
            ))}
          </div>
          <label htmlFor="observacion-repartidor">Descripción, reporte o reclamo (opcional)</label>
          <textarea
            id="observacion-repartidor"
            maxLength={500}
            rows={4}
            value={observacion}
            onChange={event => setObservacion(event.target.value)}
          />
          <small>{observacion.length}/500 caracteres</small>
          <button className="primary-button" type="submit" disabled={!calificacion || enviandoCalificacion}>
            {enviandoCalificacion ? 'Enviando…' : 'Enviar calificación'}
          </button>
        </form>
      )}
      {data.estado_pedido === 'Pendiente' && <button className="secondary-button cancel-order" onClick={() => { setActionError(''); setConfirming(true) }}>Cancelar pedido</button>}
      {confirming && <DialogoPedido titleId="cancelar-pedido" busy={busy} onDismiss={() => setConfirming(false)}>
        <h2 id="cancelar-pedido">¿Cancelar el pedido #{data.id_pedido}?</h2>
        <p>Si confirmas, la sede dejará de preparar este pedido. Esta acción es definitiva.</p>
        <div className="form-actions">
          <button autoFocus className="secondary-button" disabled={busy} onClick={() => setConfirming(false)}>Conservar pedido</button>
          <button className="primary-button" disabled={busy} onClick={cancelOrder}>{busy ? 'Cancelando…' : 'Sí, cancelar pedido'}</button>
        </div>
      </DialogoPedido>}
    </section>}
  </main>
}
