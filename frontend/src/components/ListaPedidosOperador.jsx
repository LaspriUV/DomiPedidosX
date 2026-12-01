import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import '../pages/operaciones.css'

const metodosPago = {
  efectivo: 'Efectivo',
  tarjeta: 'Tarjeta',
  transferencia: 'Transferencia',
}

function numeroPedido(id) {
  return `DX-${String(id).padStart(4, '0')}`
}

function fechaPedido(valor) {
  const fecha = new Date(valor)
  return Number.isNaN(fecha.getTime()) ? valor : fecha.toLocaleString()
}

export default function ListaPedidosOperador({ user, sedeSeleccionada = '' }) {
  const [pedidos, setPedidos] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const solicitudActiva = useRef(false)

  const cargarPedidos = useCallback(async () => {
    if (solicitudActiva.current) return
    solicitudActiva.current = true
    setCargando(true)
    try {
      const query = new URLSearchParams({ todos: 'true' })
      if (sedeSeleccionada) query.set('sede', sedeSeleccionada)
      const respuesta = await api(`/management/orders/?${query}`)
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
    cargarPedidos()
  }, [cargarPedidos])

  return (
    <section className="operator-orders" aria-labelledby="operator-history-title">
      <div className="operator-orders-heading">
        <div>
          <h2 id="operator-history-title">Lista de pedidos</h2>
          <p>
            {user?.role === 'admin'
              ? 'Pedidos de todas las sedes o de la sede seleccionada, incluidos los entregados y cancelados.'
              : 'Todos los pedidos asociados a la sede, incluidos los entregados y cancelados.'}
          </p>
        </div>
        <button
          className="ops-button ops-button-secondary"
          type="button"
          onClick={cargarPedidos}
          disabled={cargando}
        >
          {cargando ? 'Actualizando…' : 'Actualizar lista'}
        </button>
      </div>

      {error && <p className="ops-alert ops-alert-error" role="alert">{error}</p>}
      {cargando && pedidos.length === 0 ? (
        <p className="courier-empty">Cargando pedidos…</p>
      ) : pedidos.length === 0 ? (
        <p className="courier-empty">
          {user?.role === 'admin'
            ? 'No hay pedidos registrados para el filtro seleccionado.'
            : 'No hay pedidos registrados para tu sede.'}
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
              <div className="operator-history-meta">
                <span><strong>Cliente:</strong> {pedido.cliente_final ? 'CLIENTE-FINAL · ' : ''}{pedido.cliente_nombre || `Cliente #${pedido.cliente}`}</span>
                {pedido.telefono_cliente && <span><strong>Teléfono:</strong> {pedido.telefono_cliente}</span>}
                <span><strong>Fecha:</strong> {fechaPedido(pedido.fecha_hora_pedido)}</span>
                <span><strong>Entrega:</strong> {pedido.modalidad === 'mostrador' ? 'Recogida en mostrador' : 'A domicilio'}</span>
                {pedido.modalidad !== 'mostrador' && pedido.direccion_entrega && (
                  <span><strong>Dirección:</strong> {pedido.direccion_entrega}</span>
                )}
                {pedido.metodo_pago && (
                  <span><strong>Pago:</strong> {metodosPago[pedido.metodo_pago] || pedido.metodo_pago}</span>
                )}
              </div>
              <ul className="courier-order-items">
                {pedido.detalles.map(linea => (
                  <li key={linea.id_linea}>{linea.cantidad} × {linea.nombre_producto}</li>
                ))}
              </ul>
              {pedido.notas_cliente && (
                <p><strong>Notas:</strong> {pedido.notas_cliente}</p>
              )}
              {pedido.calificacion_repartidor != null && (
                <p>
                  <strong>Calificación del repartidor:</strong>{' '}
                  {'★'.repeat(pedido.calificacion_repartidor)}
                  {'☆'.repeat(5 - pedido.calificacion_repartidor)}
                  {' '}({pedido.calificacion_repartidor}/5)
                </p>
              )}
              {pedido.observacion_repartidor && (
                <p className="operator-courier-observation">
                  <strong>Observaciones sobre el servicio de entrega:</strong>{' '}
                  {pedido.observacion_repartidor}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
