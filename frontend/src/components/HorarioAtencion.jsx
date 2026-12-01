import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { textoHorario } from '../utils/horario.js'
import './operacion-horario.css'

export default function HorarioAtencion({ user }) {
  const [sedes, setSedes] = useState([])
  const [sedeId, setSedeId] = useState('')
  const [horario, setHorario] = useState(null)
  const [apertura, setApertura] = useState('')
  const [cierre, setCierre] = useState('')
  const [cargandoSedes, setCargandoSedes] = useState(true)
  const [cargandoHorario, setCargandoHorario] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setCargandoSedes(true)
    api('/management/branches/', { signal: controller.signal })
      .then(data => {
        if (!Array.isArray(data)) throw new Error('El servidor devolvió una lista de sedes inválida.')
        const disponibles = user?.role === 'operator'
          ? data.filter(sede => String(sede.id_sede) === String(user.sede || ''))
          : data
        setSedes(disponibles)
        const asignada = user?.role === 'operator' ? String(user.sede || '') : ''
        setSedeId(user?.role === 'operator'
          ? (disponibles[0] ? asignada : '')
          : String(disponibles[0]?.id_sede || ''))
      })
      .catch(err => {
        if (err.name !== 'AbortError') setError(err.message)
      })
      .finally(() => {
        if (!controller.signal.aborted) setCargandoSedes(false)
      })
    return () => controller.abort()
  }, [user?.role, user?.sede])

  useEffect(() => {
    if (!sedeId) {
      setHorario(null)
      setCargandoHorario(false)
      return
    }
    const controller = new AbortController()
    setCargandoHorario(true)
    setError('')
    api(`/branches/${sedeId}/horario/`, { auth: false, signal: controller.signal })
      .then(data => {
        setHorario(data)
        setApertura(data.horario_atencion_apertura.slice(0, 5))
        setCierre(data.horario_atencion_cierre.slice(0, 5))
      })
      .catch(err => {
        if (err.name !== 'AbortError') setError(err.message)
      })
      .finally(() => {
        if (!controller.signal.aborted) setCargandoHorario(false)
      })
    return () => controller.abort()
  }, [sedeId, revision])

  async function guardar(event) {
    event.preventDefault()
    if (!sedeId || guardando) return
    if (apertura === cierre) {
      setError('La hora de apertura y cierre deben ser diferentes.')
      return
    }
    setGuardando(true)
    setError('')
    setMensaje('')
    try {
      const actualizado = await api(`/branches/${sedeId}/horario/`, {
        method: 'PATCH',
        body: JSON.stringify({
          horario_atencion_apertura: apertura,
          horario_atencion_cierre: cierre,
        }),
      })
      setHorario(actualizado)
      setMensaje(`Horario guardado: ${textoHorario(actualizado)}`)
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(false)
    }
  }

  const cargando = cargandoSedes || cargandoHorario

  return (
    <section className="operator-hours" aria-labelledby="operator-hours-title">
      <header className="operator-hours-heading">
        <div>
          <h2 id="operator-hours-title">Horario de atención</h2>
          <p>Fuera de este horario no se podrán agregar productos ni registrar pedidos.</p>
        </div>
        <button
          className="ops-button ops-button-secondary"
          type="button"
          onClick={() => setRevision(value => value + 1)}
          disabled={cargando || !sedeId}
        >
          Actualizar
        </button>
      </header>

      {error && <p className="ops-alert ops-alert-error" role="alert">{error}</p>}
      {mensaje && <p className="ops-alert ops-alert-success" role="status">{mensaje}</p>}
      {cargandoSedes && sedes.length === 0 ? (
        <p className="courier-empty">Cargando sedes…</p>
      ) : !sedes.length ? (
        <p className="courier-empty">No hay sedes disponibles para configurar.</p>
      ) : (
        <form className="operator-hours-form" onSubmit={guardar}>
          {user?.role === 'admin' && (
            <label>
              Sede
              <select value={sedeId} disabled={cargando || guardando} onChange={event => setSedeId(event.target.value)}>
                {sedes.map(sede => (
                  <option key={sede.id_sede} value={sede.id_sede}>{sede.nombre_sede}</option>
                ))}
              </select>
            </label>
          )}
          {user?.role !== 'admin' && horario && <p><strong>Sede:</strong> {horario.nombre_sede}</p>}
          <div className="operator-hours-fields">
            <label>
              Apertura
              <input type="time" required value={apertura} disabled={cargando || guardando} onChange={event => setApertura(event.target.value)} />
            </label>
            <label>
              Cierre
              <input type="time" required value={cierre} disabled={cargando || guardando} onChange={event => setCierre(event.target.value)} />
            </label>
          </div>
          <p className="operator-hours-help">
            Si el cierre es anterior a la apertura, se entiende que el servicio continúa después de medianoche.
            Ejemplo: 4:00 p. m.–1:00 a. m.
          </p>
          {horario && (
            <p role="status">
              La sede está {horario.esta_abierta ? 'abierta' : 'cerrada'} según el horario guardado ({textoHorario(horario)}).
            </p>
          )}
          <div className="operator-hours-actions">
            <button
              className="ops-button ops-button-secondary"
              type="button"
              disabled={guardando}
              onClick={() => {
                setApertura('16:00')
                setCierre('01:00')
                setError('')
                setMensaje('')
              }}
            >
              Cargar ejemplo 4:00 p. m.–1:00 a. m.
            </button>
            <button className="ops-button ops-button-primary" type="submit" disabled={cargando || guardando || !sedeId}>
              {guardando ? 'Guardando…' : 'Guardar horario'}
            </button>
          </div>
        </form>
      )}
    </section>
  )
}
