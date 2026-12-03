import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import '../pages/operaciones.css'

function numeroPedido(id) {
  return `DX-${String(id).padStart(4, '0')}`
}

export default function PedidosActivosOperador({ user, sedeSeleccionada = '' }) {
  const [pedidos, setPedidos] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [pedidoOcupado, setPedidoOcupado] = useState(null)
  const solicitudActiva = useRef(false)

  const cargarPedidos = useCallback(async (manual = false) => {
    if (solicitudActiva.current) return
    solicitudActiva.current = true
    if (manual) setCargando(true)
    try {
      const filtroSede = sedeSeleccionada
        ? `?sede=${encodeURIComponent(sedeSeleccionada)}`
        : ''
      const respuesta = await api(`/management/orders/${filtroSede}`)
      if (!Array.isArray(respuesta)) {
        throw new Error('El servidor devolvió una lista de pedidos inválida.')
      }
      setPedidos(respuesta)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
      solicitudActiva.current = false
    }
  }, [sedeSeleccionada])

  useEffect(() => {
    cargarPedidos(true)
    const interval = setInterval(() => cargarPedidos(), 15000)
    return () => clearInterval(interval)
  }, [cargarPedidos])

  async function cancelarPedido(pedido) {
    if (
      pedido.estado_pedido !== 'Pendiente' ||
      !window.confirm(
        `¿Cancelar ${numeroPedido(pedido.id_pedido)}? Solo puede cancelarse antes de que cocina inicie la preparación.`
      )
    ) {
      return
    }

    setPedidoOcupado(pedido.id_pedido)
    setError('')
    setMensaje('')
    try {
      const resultado = await api(`/orders/${pedido.id_pedido}/cancel/`, { method: 'POST' })
      setMensaje(resultado.message || `${numeroPedido(pedido.id_pedido)} fue cancelado.`)
      await cargarPedidos(true)
    } catch (err) {
      setError(err.message)
      await cargarPedidos()
    } finally {
      setPedidoOcupado(null)
    }
  }

  async function confirmarRecogida(pedido) {
    setPedidoOcupado(pedido.id_pedido)
    setError('')
    setMensaje('')
    try {
      await api(`/pedidos/${pedido.id_pedido}/estado/`, {
        method: 'PATCH',
        body: JSON.stringify({ estado: 'Entregado' }),
      })
      setMensaje(`${numeroPedido(pedido.id_pedido)} fue entregado al cliente.`)
      await cargarPedidos(true)
    } catch (err) {
      setError(err.message)
      await cargarPedidos()
    } finally {
      setPedidoOcupado(null)
    }
  }

  return (
    <section className="operator-orders" aria-labelledby="operator-orders-title">
      <div className="operator-orders-heading">
        <div>
          <h2 id="operator-orders-title">Pedidos activos</h2>
          <p>
            {user?.role === 'admin'
              ? 'Consulta los pedidos activos de todas las sedes o filtra por una sede.'
              : 'Solo puedes cancelar mientras siga pendiente; confirma la recogida de mostrador al entregar el pedido.'}
          </p>
        </div>
        <button
          className="ops-button ops-button-secondary"
          type="button"
          onClick={() => cargarPedidos(true)}
          disabled={cargando}
        >
          {cargando ? 'Actualizando…' : 'Actualizar pedidos'}
        </button>
      </div>

      {error && <p className="ops-alert ops-alert-error" role="alert">{error}</p>}
      {mensaje && <p className="ops-alert ops-alert-success" role="status">{mensaje}</p>}

      {cargando && pedidos.length === 0 ? (
        <p className="courier-empty">Cargando pedidos…</p>
      ) : pedidos.length === 0 ? (
        <p className="courier-empty">
          {user?.role === 'admin'
            ? 'No hay pedidos activos para el filtro seleccionado.'
            : 'No hay pedidos activos en tu sede.'}
        </p>
      ) : (
        <div className="operator-orders-list">
          {pedidos.map(pedido => (
            <article className="operator-order-card" key={pedido.id_pedido}>
              <div className="courier-order-top">
                <h3>{numeroPedido(pedido.id_pedido)}</h3>
                <span className="ops-status">{pedido.estado_pedido}</span>
              </div>
              {user?.role === 'admin' && <p><strong>Sede:</strong> {pedido.sede_nombre}</p>}
              <p>
                {pedido.cliente_final ? 'CLIENTE-FINAL · ' : ''}
                {pedido.cliente_nombre || `Cliente #${pedido.cliente}`} · {' '}
                {pedido.modalidad === 'mostrador' ? 'Recogida en mostrador' : pedido.direccion_entrega || 'Recogida en sede'}
              </p>
              {pedido.telefono_cliente && <p>Teléfono: {pedido.telefono_cliente}</p>}
              <ul className="courier-order-items">
                {pedido.detalles.map(linea => (
                  <li key={linea.id_linea}>{linea.cantidad} × {linea.nombre_producto}</li>
                ))}
              </ul>
              {user?.role === 'operator' && pedido.estado_pedido === 'Pendiente' ? (
                <button
                  className="ops-button ops-button-primary operator-order-action"
                  type="button"
                  disabled={pedidoOcupado === pedido.id_pedido}
                  onClick={() => cancelarPedido(pedido)}
                >
                  {pedidoOcupado === pedido.id_pedido ? 'Cancelando…' : 'Cancelar pedido'}
                </button>
              ) : user?.role === 'operator' && pedido.estado_pedido === 'En Camino' && pedido.modalidad === 'mostrador' ? (
                <button
                  className="ops-button ops-button-primary operator-order-action"
                  type="button"
                  disabled={pedidoOcupado === pedido.id_pedido}
                  onClick={() => confirmarRecogida(pedido)}
                >
                  {pedidoOcupado === pedido.id_pedido ? 'Confirmando…' : 'Confirmar recogida'}
                </button>
              ) : user?.role === 'operator' ? (
                <p className="operator-cancel-note">
                  Cocina ya inició el flujo; este pedido no se puede cancelar.
                </p>
              ) : null}
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
