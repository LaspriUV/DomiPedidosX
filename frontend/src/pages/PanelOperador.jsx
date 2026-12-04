import { useEffect, useState, useCallback } from 'react'
import {
  api,
  getBranchCapacity,
  getOperatorCapacityAlerts,
  markNotificationAsRead,
} from '../api.js'
import HorarioAtencion from '../components/HorarioAtencion.jsx'
import PedidosActivosOperador from '../components/PedidosActivosOperador.jsx'
import ListaPedidosOperador from '../components/ListaPedidosOperador.jsx'
import AlertaCapacidadOperador from '../components/AlertaCapacidadOperador.jsx'

export default function PanelOperador({
  user,
  onOpenMenu,
  onNewOrder,
  onOpenInventory,
  onOpenTeam,
  onLogout,
  onError,
}) {
  const [activeTab, setActiveTab] = useState('categorias')
  const [categorias, setCategorias] = useState([])
  const [nuevaCategoria, setNuevaCategoria] = useState('')
  const [busy, setBusy] = useState(false)
  const [mensaje, setMensaje] = useState('')
  const [localError, setLocalError] = useState('')
  const [alertasStock, setAlertasStock] = useState([])
  const [errorAlertasStock, setErrorAlertasStock] = useState('')
  const [cargandoAlertasStock, setCargandoAlertasStock] = useState(true)
  const [revisionAlertasStock, setRevisionAlertasStock] = useState(0)
  const [sedes, setSedes] = useState([])
  const [sedeSeleccionada, setSedeSeleccionada] = useState('')
  const [capacidadSede, setCapacidadSede] = useState(null)
  const [alertasCapacidad, setAlertasCapacidad] = useState([])

  const sedeId =
    user?.role === 'admin'
      ? Number(sedeSeleccionada) || sedes[0]?.id_sede || null
      : user?.sede ?? null

  const cargarEstadoCapacidad = useCallback(async () => {
    if (!sedeId) return
    try {
      const [capData, alertasData] = await Promise.all([
        getBranchCapacity(sedeId),
        getOperatorCapacityAlerts(),
      ])
      setCapacidadSede(capData)
      setAlertasCapacidad(alertasData)
    } catch (err) {
      console.error('Error consultando capacidad de sede:', err)
    }
  }, [sedeId])

  useEffect(() => {
    cargarEstadoCapacidad()
    const intervalId = setInterval(cargarEstadoCapacidad, 20000)
    return () => clearInterval(intervalId)
  }, [cargarEstadoCapacidad])

  const handleDescartarAlerta = async (notificacionId) => {
    await markNotificationAsRead(notificacionId)
    setAlertasCapacidad((prev) => prev.filter((a) => a.id !== notificacionId))
  }
  const reportError = msg => {
    setLocalError(msg)
    if (onError) onError(msg)
  }

  useEffect(() => {
    cargarCategorias()
  }, [])

  useEffect(() => {
    if (user?.role !== 'admin') return
    let vigente = true
    api('/management/branches/')
      .then(data => {
        if (!Array.isArray(data)) {
          throw new Error('El servidor devolvió una lista de sedes inválida.')
        }
        if (vigente) setSedes(data)
      })
      .catch(err => {
        if (vigente) reportError('Error al cargar sedes: ' + err.message)
      })
    return () => {
      vigente = false
    }
  }, [user?.role])

  useEffect(() => {
    let vigente = true
    let consultando = false
    const controller = new AbortController()
    async function cargarAlertasStock() {
      if (consultando) return
      consultando = true
      try {
        const data = await api('/management/inventory/alerts/', { signal: controller.signal })
        if (!Array.isArray(data)) {
          throw new Error('El servidor devolvió una lista de alertas inválida.')
        }
        if (vigente) {
          setAlertasStock(data)
          setErrorAlertasStock('')
        }
      } catch (err) {
        if (vigente && err.name !== 'AbortError') setErrorAlertasStock(err.message)
      } finally {
        consultando = false
        if (vigente) setCargandoAlertasStock(false)
      }
    }

    setCargandoAlertasStock(true)
    cargarAlertasStock()
    const interval = window.setInterval(cargarAlertasStock, 30000)
    const onStorage = event => { if (event.key === 'domi_menu_revision') cargarAlertasStock() }
    window.addEventListener('focus', cargarAlertasStock)
    window.addEventListener('domi:inventory-updated', cargarAlertasStock)
    window.addEventListener('storage', onStorage)
    return () => {
      vigente = false
      controller.abort()
      window.clearInterval(interval)
      window.removeEventListener('focus', cargarAlertasStock)
      window.removeEventListener('domi:inventory-updated', cargarAlertasStock)
      window.removeEventListener('storage', onStorage)
    }
  }, [revisionAlertasStock])

  async function cargarCategorias() {
    setLocalError('')
    try {
      const data = await api('/management/categories/')
      setCategorias(Array.isArray(data) ? data : [])
    } catch (err) {
      reportError('Error al cargar categorías: ' + err.message)
    }
  }

  async function crearCategoria(e) {
    e.preventDefault()
    if (!nuevaCategoria.trim()) return
    setBusy(true)
    setLocalError('')
    try {
      await api('/management/categories/', {
        method: 'POST',
        body: JSON.stringify({ nombre: nuevaCategoria.trim(), activo: true }),
      })
      setNuevaCategoria('')
      setMensaje('Categoría creada exitosamente')
      setTimeout(() => setMensaje(''), 3000)
      cargarCategorias()
    } catch (err) {
      reportError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function alternarEstado(id, estadoActual, nombre) {
    if (!estadoActual && !window.confirm(`¿Estás seguro de habilitar la categoría ${nombre}?`)) return
    if (
      estadoActual &&
      !window.confirm(
        `¿Estás seguro de deshabilitar la categoría ${nombre}? Los productos asociados dejarán de mostrarse.`
      )
    )
      return

    setLocalError('')
    try {
      await api(`/management/categories/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify({ activo: !estadoActual }),
      })
      cargarCategorias()
    } catch (err) {
      reportError(err.message)
    }
  }

  return (
    <div className="admin-layout" style={{ padding: '2rem', maxWidth: '1200px', margin: '0 auto' }}>
      <header
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '2rem',
          gap: '1rem',
          flexWrap: 'wrap',
        }}
      >
        <div className="login-brand">
          <span className="brand-mark">D</span>
          <strong>Panel Operador</strong>
        </div>
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          {onNewOrder && (
            <button className="primary-button" onClick={onNewOrder}>Crear pedido</button>
          )}
          {onOpenMenu && (
            <button className="secondary-button" onClick={onOpenMenu}>
              Gestionar menú
            </button>
          )}
          {onOpenInventory && (
            <button className="secondary-button" onClick={onOpenInventory}>
              Inventario
            </button>
          )}
          {onOpenTeam && (
            <button className="secondary-button" onClick={onOpenTeam}>
              Gestionar personal
            </button>
          )}
          <button className="link-button" onClick={onLogout}>
            Cerrar sesión
          </button>
        </div>
      </header>

      <nav className="operator-tabs" aria-label="Secciones del operador">
        <button
          className="operator-tab"
          aria-pressed={activeTab === 'categorias'}
          onClick={() => setActiveTab('categorias')}
        >
          Gestión de Categorías
        </button>
        <button
          className="operator-tab"
          aria-pressed={activeTab === 'pedidos'}
          onClick={() => setActiveTab('pedidos')}
        >
          Pedidos activos
        </button>
        <button
          className="operator-tab"
          aria-pressed={activeTab === 'lista-pedidos'}
          onClick={() => setActiveTab('lista-pedidos')}
        >
          Lista de pedidos
        </button>
        <button
          className="operator-tab operator-notifications-tab"
          aria-pressed={activeTab === 'notificaciones'}
          onClick={() => setActiveTab('notificaciones')}
        >
          Notificaciones
          {alertasStock.length > 0 && (
            <span
              className="operator-notification-count"
              aria-label={`${alertasStock.length} ${alertasStock.length === 1 ? 'alerta' : 'alertas'} de stock`}
            >
              {alertasStock.length}
            </span>
          )}
        </button>
        <button
          className="operator-tab"
          aria-pressed={activeTab === 'horario'}
          onClick={() => setActiveTab('horario')}
        >
          Horario de atención
        </button>
      </nav>

      {activeTab !== 'notificaciones' && alertasStock.length > 0 && <div className="inventory-low-notice" role="status">
        <strong>{alertasStock.length} {alertasStock.length === 1 ? 'producto necesita' : 'productos necesitan'} reabastecimiento.</strong>{' '}
        <button type="button" className="inline-link" onClick={() => setActiveTab('notificaciones')}>Ver alertas de stock</button>
      </div>}
      {activeTab !== 'notificaciones' && errorAlertasStock && <p role="alert" className="error-message">No se pudieron actualizar las alertas de inventario. <button className="inline-link" onClick={() => setActiveTab('notificaciones')}>Revisar alertas</button></p>}

      {localError && (
        <p className="error-message" role="alert" style={{ marginBottom: '1rem' }}>
          {localError}
        </p>
      )}

      {user?.role === 'admin' && ['pedidos', 'lista-pedidos'].includes(activeTab) && (
        <label className="operator-branch-filter">
          Sede de los pedidos
          <select
            value={sedeSeleccionada}
            onChange={event => setSedeSeleccionada(event.target.value)}
          >
            <option value="">Todas las sedes</option>
            {sedes.map(sede => (
              <option key={sede.id_sede} value={sede.id_sede}>
                {sede.nombre_sede}
              </option>
            ))}
          </select>
        </label>
      )}

      {activeTab === 'categorias' && (
        <section>
          <h2>Categorías del Menú</h2>

          <form
            onSubmit={crearCategoria}
            style={{ display: 'flex', gap: '1rem', marginBottom: '2rem', marginTop: '1rem' }}
          >
            <input
              type="text"
              placeholder="Nombre de la nueva categoría"
              value={nuevaCategoria}
              onChange={e => setNuevaCategoria(e.target.value)}
              required
              style={{ flex: 1, padding: '0.5rem' }}
            />
            <button className="primary-button" type="submit" disabled={busy}>
              {busy ? 'Creando...' : 'Crear Categoría'}
            </button>
          </form>

          {mensaje && <p style={{ color: 'green', marginBottom: '1rem' }}>{mensaje}</p>}

          <table style={{ width: '100%', textAlign: 'left', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid #eee' }}>
                <th style={{ padding: '0.75rem' }}>ID</th>
                <th style={{ padding: '0.75rem' }}>Nombre</th>
                <th style={{ padding: '0.75rem' }}>Estado</th>
                <th style={{ padding: '0.75rem', textAlign: 'right' }}>Acción</th>
              </tr>
            </thead>
            <tbody>
              {categorias.length === 0 ? (
                <tr>
                  <td colSpan="4" style={{ padding: '1rem', textAlign: 'center' }}>
                    No hay categorías registradas.
                  </td>
                </tr>
              ) : (
                categorias.map(cat => (
                  <tr
                    key={cat.id}
                    style={{ borderBottom: '1px solid #eee', opacity: cat.activo ? 1 : 0.6 }}
                  >
                    <td style={{ padding: '0.75rem' }}>{cat.id}</td>
                    <td style={{ padding: '0.75rem' }}>{cat.nombre}</td>
                    <td style={{ padding: '0.75rem' }}>
                      <span style={{ color: cat.activo ? 'green' : 'red', fontWeight: 'bold' }}>
                        {cat.activo ? 'Habilitada' : 'Deshabilitada'}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem', textAlign: 'right' }}>
                      <button
                        onClick={() => alternarEstado(cat.id, cat.activo, cat.nombre)}
                        style={{
                          padding: '0.5rem 1rem',
                          cursor: 'pointer',
                          background: cat.activo ? '#ffebee' : '#e8f5e9',
                          border: 'none',
                          borderRadius: '4px',
                          color: cat.activo ? '#c62828' : '#2e7d32',
                        }}
                      >
                        {cat.activo ? 'Deshabilitar' : 'Habilitar'}
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>
      )}
      <AlertaCapacidadOperador
        capacidad={capacidadSede}
        alertas={alertasCapacidad}
       onDescartarAlerta={handleDescartarAlerta}
      />
      {activeTab === 'pedidos' && (
        <PedidosActivosOperador
          user={user}
          sedeSeleccionada={user?.role === 'admin' ? sedeSeleccionada : ''}
        />
      )}
      {activeTab === 'lista-pedidos' && (
        <ListaPedidosOperador
          user={user}
          sedeSeleccionada={user?.role === 'admin' ? sedeSeleccionada : ''}
        />
      )}
      {activeTab === 'horario' && <HorarioAtencion user={user} />}
      {activeTab === 'notificaciones' && (
        <section className="operator-orders" aria-labelledby="operator-notifications-title">
          <div className="operator-orders-heading">
            <div>
              <h2 id="operator-notifications-title">Notificaciones</h2>
              <p>Alertas de productos activos en el mínimo de inventario o por debajo de él.</p>
            </div>
            <button
              className="ops-button ops-button-secondary"
              type="button"
              onClick={() => setRevisionAlertasStock(value => value + 1)}
              disabled={cargandoAlertasStock}
            >
              {cargandoAlertasStock ? 'Actualizando…' : 'Actualizar alertas'}
            </button>
          </div>
          {errorAlertasStock && <p className="ops-alert ops-alert-error" role="alert">{errorAlertasStock}</p>}
          {cargandoAlertasStock && alertasStock.length === 0 ? (
            <p className="courier-empty">Consultando inventario…</p>
          ) : alertasStock.length === 0 && !errorAlertasStock ? (
            <p className="courier-empty">No hay productos en el mínimo de stock.</p>
          ) : (
            <div className="operator-orders-list">
              {alertasStock.map(alerta => (
                <article className="operator-order-card operator-stock-alert" key={alerta.id_inventario}>
                  <div className="courier-order-top">
                    <h3>{alerta.nombre_producto}</h3>
                    <span className={`ops-status ${alerta.nivel === 'agotado' ? 'operator-stock-empty' : 'operator-stock-low'}`}>
                      {alerta.nivel === 'agotado' ? 'Agotado' : 'Stock bajo'}
                    </span>
                  </div>
                  <p><strong>Sede:</strong> {alerta.nombre_sede}</p>
                  <p>
                    Quedan <strong>{alerta.cantidad_disponible}</strong> unidades; el mínimo configurado es{' '}
                    <strong>{alerta.stock_minimo}</strong>.
                  </p>
                </article>
              ))}
            </div>
          )}
          <p className="operator-notifications-refresh-note">Las alertas se revisan automáticamente cada 30 segundos.</p>
          {onOpenInventory && <button type="button" className="secondary-button" onClick={onOpenInventory}>Reabastecer inventario</button>}
        </section>
      )}
    </div>
  )
}
