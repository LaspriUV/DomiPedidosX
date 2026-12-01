import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import CabeceraOperativa from '../components/CabeceraOperativa.jsx'
import './operaciones.css'

const COLUMNAS = [
  { key: 'recibidos', title: 'Pendiente', next: 'Preparando', action: 'Iniciar preparación' },
  { key: 'en_preparacion', title: 'En preparación', next: 'En Camino', action: 'Marcar en camino' },
  { key: 'en_camino', title: 'En Camino', next: null, action: null },
]

const TABLERO_VACIO = { recibidos: [], en_preparacion: [], en_camino: [] }

function numeroPedido(id) {
  return `DX-${String(id).padStart(4, '0')}`
}

function minutosTranscurridos(fecha) {
  const minutos = Math.max(0, Math.floor((Date.now() - new Date(fecha).getTime()) / 60000))
  return `${minutos} min`
}

export default function TableroCocina({ user, onLogout }) {
  const [tablero, setTablero] = useState(TABLERO_VACIO)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [actualizado, setActualizado] = useState(null)
  const [pedidoOcupado, setPedidoOcupado] = useState(null)
  const [confirmacion, setConfirmacion] = useState('')
  const solicitudActiva = useRef(false)

  const cargarTablero = useCallback(async (manual = false) => {
    if (solicitudActiva.current) return
    solicitudActiva.current = true
    if (manual) setCargando(true)
    try {
      const respuesta = await api('/pedidos/cocina/')
      const columnas = respuesta?.pedidos_por_estado
      if (
        !columnas ||
        !Array.isArray(columnas.recibidos) ||
        !Array.isArray(columnas.en_preparacion) ||
        !Array.isArray(columnas.en_camino)
      ) {
        throw new Error('El servidor devolvió un tablero de cocina inválido.')
      }
      setTablero(columnas)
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
    cargarTablero(true)
    const interval = setInterval(() => cargarTablero(), 5000)
    return () => clearInterval(interval)
  }, [cargarTablero])

  async function cambiarEstado(pedido, nuevoEstado) {
    setPedidoOcupado(pedido.id_pedido)
    setError('')
    setConfirmacion('')
    try {
      await api(`/pedidos/${pedido.id_pedido}/estado/`, {
        method: 'PATCH',
        body: JSON.stringify({ estado: nuevoEstado }),
      })
      setConfirmacion(`${numeroPedido(pedido.id_pedido)} pasó a ${nuevoEstado}.`)
      await cargarTablero(true)
    } catch (err) {
      setError(err.message)
      await cargarTablero()
    } finally {
      setPedidoOcupado(null)
    }
  }

  return (
    <div className="ops-page kitchen-page">
      <CabeceraOperativa user={user} onLogout={onLogout} />
      <div className="ops-subnav">
        <span className="ops-subnav-label">COCINERO</span>
        <span className="ops-subnav-active">Tablero de cocina</span>
      </div>

      <main className="ops-main">
        <div className="ops-context">
          <strong>COCINERO</strong>
          <span>Pedidos en tiempo real</span>
        </div>
        <div className="ops-title-row">
          <div>
            <h1>Tablero de cocina</h1>
            <p>Gestiona los pedidos de tu sede y actualiza su preparación.</p>
          </div>
          <button
            className="ops-button ops-button-secondary"
            type="button"
            onClick={() => cargarTablero(true)}
            disabled={cargando}
          >
            {cargando ? 'Actualizando…' : 'Actualizar tablero'}
          </button>
        </div>

        <div className="ops-sync" role="status">
          <strong>
            {actualizado
              ? `Última actualización: ${actualizado.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
              : 'Conectando con cocina…'}
          </strong>
          <span>Actualización automática cada 5 segundos</span>
        </div>
        {error && (
          <div className="ops-alert ops-alert-error" role="alert">
            <span>{error}</span>
            <button type="button" onClick={() => cargarTablero(true)} disabled={cargando}>
              Reintentar
            </button>
          </div>
        )}
        {confirmacion && <p className="ops-alert ops-alert-success" role="status">{confirmacion}</p>}

        <section className="kitchen-board" aria-label="Tablero Kanban de pedidos">
          {COLUMNAS.map(columna => (
            <section
              className={`kitchen-lane kitchen-lane-${columna.key}`}
              key={columna.key}
              aria-labelledby={`lane-${columna.key}`}
            >
              <header className="kitchen-lane-heading">
                <h2 id={`lane-${columna.key}`}>{columna.title}</h2>
                <span>{tablero[columna.key].length}</span>
              </header>
              <div className="kitchen-lane-indicator" />
              {cargando && tablero[columna.key].length === 0 ? (
                <p className="kitchen-empty">Cargando pedidos…</p>
              ) : tablero[columna.key].length === 0 ? (
                <p className="kitchen-empty">Sin pedidos en esta etapa.</p>
              ) : (
                tablero[columna.key].map(pedido => (
                  <article className="kitchen-order" key={pedido.id_pedido}>
                    <div className="kitchen-order-heading">
                      <h3>{numeroPedido(pedido.id_pedido)}</h3>
                      <span>{minutosTranscurridos(pedido.fecha_hora_pedido)}</span>
                    </div>
                    <p className="kitchen-order-meta">
                      {pedido.sede_nombre || user.sede_nombre || 'Sede asignada'}
                      {pedido.modalidad ? ` · ${pedido.modalidad}` : ''}
                    </p>
                    <ul className="kitchen-order-items">
                      {pedido.detalles.map(linea => (
                        <li key={linea.id_linea}>
                          {linea.cantidad} × {linea.nombre_producto}
                        </li>
                      ))}
                    </ul>
                    {pedido.notas_cliente && (
                      <div className="kitchen-order-note">
                        <strong>Observaciones</strong>
                        <span>{pedido.notas_cliente}</span>
                      </div>
                    )}
                    {columna.next ? (
                      <button
                        className="ops-button ops-button-primary kitchen-order-action"
                        type="button"
                        disabled={pedidoOcupado === pedido.id_pedido}
                        onClick={() => cambiarEstado(pedido, columna.next)}
                      >
                        {pedidoOcupado === pedido.id_pedido ? 'Guardando…' : columna.action}
                      </button>
                    ) : (
                      <p className="kitchen-ready-note">En ruta o pendiente de aceptación por el repartidor</p>
                    )}
                  </article>
                ))
              )}
            </section>
          ))}
        </section>
        <p className="ops-footnote">Los pedidos cancelados se retiran del tablero automáticamente.</p>
      </main>
    </div>
  )
}
