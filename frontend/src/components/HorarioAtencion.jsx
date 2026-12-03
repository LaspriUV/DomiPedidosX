import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { textoHorario } from '../utils/horario.js'
import './operacion-horario.css'

const DIAS_SEMANA = [
  { valor: 0, nombre: 'Lunes' },
  { valor: 1, nombre: 'Martes' },
  { valor: 2, nombre: 'Miércoles' },
  { valor: 3, nombre: 'Jueves' },
  { valor: 4, nombre: 'Viernes' },
  { valor: 5, nombre: 'Sábado' },
  { valor: 6, nombre: 'Domingo' },
]

function textoDias(dias) {
  return DIAS_SEMANA
    .filter(dia => dias.includes(dia.valor))
    .map(dia => dia.nombre.toLocaleLowerCase('es'))
    .join(', ')
}

export default function HorarioAtencion({ user }) {
  const [sedes, setSedes] = useState([])
  const [sedeId, setSedeId] = useState('')
  const [horario, setHorario] = useState(null)
  const [apertura, setApertura] = useState('')
  const [cierre, setCierre] = useState('')
  const [diasAtencion, setDiasAtencion] = useState([])
  const [activa, setActiva] = useState(true)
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
        setDiasAtencion(data.dias_atencion)
        setActiva(data.activa)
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
    if (!diasAtencion.length) {
      setError('Selecciona al menos un día de atención.')
      return
    }
    setGuardando(true)
    setError('')
    setMensaje('')
    try {
      const actualizado = await api(`/branches/${sedeId}/horario/`, {
        method: 'PATCH',
        body: JSON.stringify({
          activa,
          dias_atencion: diasAtencion,
          horario_atencion_apertura: apertura,
          horario_atencion_cierre: cierre,
        }),
      })
      setHorario(actualizado)
      setMensaje(`Horario guardado: ${textoDias(actualizado.dias_atencion)} · ${textoHorario(actualizado)}`)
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
          <p>Configura los días, horas de atención y si la sede puede recibir pedidos.</p>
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
          <fieldset className="operator-hours-days">
            <legend>Días de atención</legend>
            <div className="operator-hours-day-options">
              {DIAS_SEMANA.map(dia => (
                <label key={dia.valor}>
                  <input
                    type="checkbox"
                    checked={diasAtencion.includes(dia.valor)}
                    disabled={cargando || guardando}
                    onChange={() => setDiasAtencion(actual => (
                      actual.includes(dia.valor)
                        ? actual.filter(valor => valor !== dia.valor)
                        : [...actual, dia.valor].sort((a, b) => a - b)
                    ))}
                  />
                  {dia.nombre}
                </label>
              ))}
            </div>
          </fieldset>
          <label className="operator-hours-active">
            <input
              type="checkbox"
              checked={activa}
              disabled={cargando || guardando}
              onChange={event => setActiva(event.target.checked)}
            />
            Sede activa
          </label>
          {horario && !diasAtencion.length && (
            <p className="operator-hours-help" role="alert">Selecciona al menos un día para poder guardar el horario.</p>
          )}
          <p className="operator-hours-help">
            La sede desactivada no aparece en el menú público y no puede recibir nuevos pedidos. El personal puede volver a activarla aquí.
          </p>
          {horario && (
            <p role="status">
              La sede está {horario.esta_abierta ? 'abierta' : 'cerrada'} según el horario guardado ({textoDias(horario.dias_atencion)} · {textoHorario(horario)}).
            </p>
          )}
          <div className="operator-hours-actions">
            <button
              className="ops-button ops-button-secondary"
              type="button"
              disabled={guardando}
              onClick={() => {
                setApertura('16:00')
                setCierre('23:00')
                setDiasAtencion([2, 3, 4, 5, 6])
                setError('')
                setMensaje('')
              }}
            >
              Cargar horario miércoles–domingo, 4:00 p. m.–11:00 p. m.
            </button>
            <button className="ops-button ops-button-primary" type="submit" disabled={cargando || guardando || !sedeId || !diasAtencion.length}>
              {guardando ? 'Guardando…' : 'Guardar horario'}
            </button>
          </div>
        </form>
      )}
    </section>
  )
}
