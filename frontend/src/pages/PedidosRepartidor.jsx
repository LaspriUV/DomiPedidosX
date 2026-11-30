import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import CabeceraOperativa from '../components/CabeceraOperativa.jsx'
import ruta from '../assets/courier-route.svg'
import './operaciones.css'

function numeroPedido(id) {
  return `DX-${String(id).padStart(4, '0')}`
}

function metodoPagoLabel(metodo) {
  return {
    efectivo: 'Efectivo al recibir',
    tarjeta: 'Tarjeta pagada',
    transferencia: 'Transferencia',
  }[metodo] || 'Método de pago no indicado'
}

export default function PedidosRepartidor({ user, onLogout }) {
  const [pedidos, setPedidos] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [actualizado, setActualizado] = useState(null)
  const [pedidoSeleccionado, setPedidoSeleccionado] = useState(null)
  const [pedidoOcupado, setPedidoOcupado] = useState(null)
  const [pedidoPorConfirmar, setPedidoPorConfirmar] = useState(null)
  const [confirmacion, setConfirmacion] = useState('')
  const solicitudActiva = useRef(false)

  const cargarPedidos = useCallback(async (manual = false) => {
    if (solicitudActiva.current) return
    solicitudActiva.current = true
    if (manual) setCargando(true)
    try {
      const respuesta = await api('/repartidor/pedidos/')
      if (!Array.isArray(respuesta)) {
        throw new Error('El servidor devolvió una lista de entregas inválida.')
      }
      setPedidos(respuesta)
      setPedidoSeleccionado(current => (
        respuesta.some(pedido => pedido.id_pedido === current)
          ? current
          : respuesta[0]?.id_pedido ?? null
      ))
      setActualizado(new Date())
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
      solicitudActiva.current = false
    }
  }, [])

  useEffect(() => {
    cargarPedidos(true)
    const interval = setInterval(() => cargarPedidos(), 10000)
    return () => clearInterval(interval)
  }, [cargarPedidos])

  async function cambiarEstado(pedido, nuevoEstado) {
    setPedidoOcupado(pedido.id_pedido)
    setError('')
    setConfirmacion('')
    try {
      await api(`/pedidos/${pedido.id_pedido}/estado/`, {
        method: 'PATCH',
        body: JSON.stringify({ estado: nuevoEstado }),
      })
      setPedidos(current => current.filter(item => item.id_pedido !== pedido.id_pedido))
      setConfirmacion(`${numeroPedido(pedido.id_pedido)} quedó registrado como entregado.`)
    } catch (err) {
      setError(err.message)
      await cargarPedidos()
    } finally {
      setPedidoOcupado(null)
      setPedidoPorConfirmar(null)
    }
  }

  async function aceptarPedido(pedido) {
    setPedidoOcupado(pedido.id_pedido)
    setError('')
    setConfirmacion('')
    try {
      await api(`/repartidor/pedidos/${pedido.id_pedido}/aceptar/`, { method: 'POST' })
      setPedidos(current => current.map(item => (
        item.id_pedido === pedido.id_pedido
          ? { ...item, asignado_a_mi: true }
          : item
      )))
      setConfirmacion(`Aceptaste el pedido ${numeroPedido(pedido.id_pedido)}.`)
    } catch (err) {
      setError(err.message)
      await cargarPedidos()
    } finally {
      setPedidoOcupado(null)
    }
  }

  const pedidoRuta = pedidos.find(pedido => pedido.id_pedido === pedidoSeleccionado) || pedidos[0]

  return (
    <div className="ops-page courier-page">
      <CabeceraOperativa user={user} onLogout={onLogout} />
      <div className="courier-mobile-nav">
        <span>REPARTIDOR</span>
        <a href="#delivery-orders">Pedidos asignados</a>
        <a href="#delivery-route">Ruta y navegación</a>
      </div>
      <div className="courier-workspace">
        <aside className="courier-sidebar">
          <span>REPARTIDOR</span>
          <a className="courier-nav-active" href="#delivery-orders">Pedidos asignados</a>
          <a href="#delivery-orders">Detalle del pedido</a>
          <a href="#delivery-route">Ruta y navegación</a>
          <div className="courier-sidebar-branch">
            {user.sede ? `Sede ${user.sede}` : 'Sin sede asignada'}
            <small>Pedidos de domicilio de tu sede</small>
          </div>
        </aside>

        <main className="courier-main">
          <div className="ops-context">
            <strong>REPARTIDOR</strong>
            <span>Pedidos asignados</span>
          </div>
          <div className="ops-title-row courier-title-row">
            <div>
              <h1>Pedidos asignados</h1>
              <p>{pedidos.length} entregas activas · Actualizadas automáticamente</p>
            </div>
            <button
              className="ops-button ops-button-secondary"
              type="button"
              onClick={() => cargarPedidos(true)}
              disabled={cargando}
            >
              {cargando ? 'Actualizando…' : 'Actualizar'}
            </button>
          </div>
          <p className="courier-shift-label">
            {user.sede ? `En turno · Sede ${user.sede}` : 'Sede no asignada'}
            {actualizado && ` · Actualizado ${actualizado.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`}
          </p>
          {error && (
            <div className="ops-alert ops-alert-error" role="alert">
              <span>{error}</span>
              <button type="button" onClick={() => cargarPedidos(true)} disabled={cargando}>
                Reintentar
              </button>
            </div>
          )}
          {confirmacion && <p className="ops-alert ops-alert-success" role="status">{confirmacion}</p>}

          <div className="courier-content-grid">
            <section className="courier-orders" id="delivery-orders" aria-label="Entregas asignadas">
              {cargando && pedidos.length === 0 ? (
                <p className="courier-empty">Buscando entregas…</p>
              ) : pedidos.length === 0 ? (
                <div className="courier-empty">
                  <h2>Sin pedidos asignados</h2>
                  <p>No tienes entregas pendientes. Mantén tu turno disponible para recibir una asignación.</p>
                </div>
              ) : (
                pedidos.map(pedido => {
                  return (
                    <article className="courier-order-card" key={pedido.id_pedido}>
                      <div className="courier-order-top">
                        <h2>{numeroPedido(pedido.id_pedido)}</h2>
                        <span className={`ops-status ${pedido.asignado_a_mi ? 'ops-status-moving' : 'ops-status-ready'}`}>
                          {pedido.estado_pedido} · {pedido.asignado_a_mi ? 'Aceptado por ti' : 'Disponible'}
                        </span>
                      </div>
                      <p className="courier-order-meta">
                        {pedido.sede_nombre || `Sede ${pedido.sede_id}`} ·{' '}
                        {pedido.asignado_a_mi ? `Asignado a ${user.username}` : 'Disponible para aceptar'}
                      </p>
                      <h3>{pedido.cliente_nombre}</h3>
                      <p className="courier-address">{pedido.direccion_entrega}</p>
                      {pedido.telefono_cliente && (
                        <a className="courier-phone" href={`tel:${pedido.telefono_cliente}`}>
                          Teléfono: {pedido.telefono_cliente}
                        </a>
                      )}
                      <p className="courier-payment">{metodoPagoLabel(pedido.metodo_pago)}</p>
                      {pedido.notas_cliente && (
                        <div className="courier-notes">
                          <strong>Observaciones de entrega</strong>
                          <span>{pedido.notas_cliente}</span>
                        </div>
                      )}
                      <ul className="courier-order-items">
                        {pedido.detalles.map(linea => (
                          <li key={linea.id_linea}>{linea.cantidad} × {linea.nombre_producto}</li>
                        ))}
                      </ul>
                      <button
                        className="ops-button ops-button-primary courier-order-action"
                        type="button"
                        disabled={pedidoOcupado === pedido.id_pedido}
                        onClick={() => (
                          pedido.asignado_a_mi
                            ? setPedidoPorConfirmar(pedido)
                            : aceptarPedido(pedido)
                        )}
                      >
                        {pedidoOcupado === pedido.id_pedido
                          ? 'Guardando…'
                          : pedido.asignado_a_mi
                            ? 'Marcar entregado'
                            : 'Aceptar pedido'}
                      </button>
                      <button
                        className="ops-button ops-button-secondary courier-order-details"
                        type="button"
                        onClick={() => {
                          setPedidoSeleccionado(pedido.id_pedido)
                          document.getElementById('delivery-route')?.scrollIntoView({ behavior: 'smooth' })
                        }}
                      >
                        Ver detalle y ruta
                      </button>
                    </article>
                  )
                })
              )}
            </section>

            <section className="courier-route-card" id="delivery-route" aria-label="Ruta de la próxima entrega">
              <h2>Tu recorrido</h2>
              <div className="courier-map" role="img" aria-label="Mapa ilustrativo de ruta de entrega">
                <span className="courier-map-park">Zona verde</span>
                <span className="courier-map-road">Calle</span>
                <span className="courier-map-origin">●</span>
                <span className="courier-map-destination">⌂</span>
                <img src={ruta} alt="" />
                <div className="courier-map-legend">
                  <span>● Ubicación actual</span>
                  <span>⌂ Destino</span>
                </div>
              </div>
              {pedidoRuta ? (
                <div className="courier-route-summary">
                  <strong>Próxima entrega · {numeroPedido(pedidoRuta.id_pedido)}</strong>
                  <p>{pedidoRuta.direccion_entrega}</p>
                  <small>Mapa ilustrativo; no representa navegación en vivo.</small>
                </div>
              ) : (
                <div className="courier-route-summary">
                  <strong>Sin destino activo</strong>
                  <p>La ruta aparecerá cuando tengas un pedido asignado.</p>
                </div>
              )}
            </section>
          </div>
          <p className="ops-footnote">Acepta el pedido para asignarlo a tu cuenta; luego confirma la entrega al destinatario.</p>
        </main>
      </div>

      {pedidoPorConfirmar && (
        <div className="ops-dialog-backdrop">
          <section className="ops-dialog" role="dialog" aria-modal="true" aria-labelledby="delivery-confirm-title">
            <h2 id="delivery-confirm-title">Confirmar entrega</h2>
            <p>
              ¿Confirmas que {numeroPedido(pedidoPorConfirmar.id_pedido)} fue recibido en{' '}
              <strong>{pedidoPorConfirmar.direccion_entrega}</strong>?
            </p>
            <div className="ops-dialog-actions">
              <button
                className="ops-button ops-button-secondary"
                type="button"
                onClick={() => setPedidoPorConfirmar(null)}
              >
                Seguir en camino
              </button>
              <button
                className="ops-button ops-button-primary"
                type="button"
                onClick={() => cambiarEstado(pedidoPorConfirmar, 'Entregado')}
                disabled={pedidoOcupado === pedidoPorConfirmar.id_pedido}
              >
                {pedidoOcupado === pedidoPorConfirmar.id_pedido ? 'Registrando…' : 'Confirmar entrega'}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
