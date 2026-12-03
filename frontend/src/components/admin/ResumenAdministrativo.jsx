import { useState } from 'react'
import useConsulta from '../../hooks/useConsulta.js'
import { money } from '../../utils/productos.js'
import { EstadoConsulta, fecha, query } from './Consultas.jsx'

export default function ResumenAdministrativo({ options }) {
  const [day, setDay] = useState(options.hoy)
  const [branch, setBranch] = useState('')
  const [kitchen, setKitchen] = useState(String(options.sedes[0]?.id_sede || ''))
  const summary = useConsulta(`/management/dashboard/?${query({ fecha: day, sede: branch })}`, 30000)
  const occupancy = useConsulta(kitchen ? `/management/kitchen-occupancy/?sede=${kitchen}` : null, 15000)
  const data = summary.data, load = occupancy.data
  return <>
    <section className="admin-section" aria-labelledby="daily-title">
      <div className="admin-section-heading"><div><h2 id="daily-title">Indicadores de la jornada</h2><p>Consulta del día en hora de Colombia.</p></div><button className="secondary-button" disabled={summary.loading} onClick={summary.retry}>Actualizar indicadores</button></div>
      <div className="admin-filters compact"><label>Fecha de la jornada<input type="date" value={day} onChange={e => setDay(e.target.value)} /></label>
        <label>Sede de los indicadores<select value={branch} onChange={e => setBranch(e.target.value)}><option value="">Todas las sedes</option>{options.sedes.map(s => <option key={s.id_sede} value={s.id_sede}>{s.nombre_sede}</option>)}</select></label></div>
      <EstadoConsulta consulta={summary} />
      {data && <>
        <dl className="admin-metrics">
          <div><dt>Pedidos del día</dt><dd>{data.pedidos}</dd><small>Creados durante la jornada</small></div>
          <div><dt>Ventas totales</dt><dd>{money(data.ventas)}</dd><small>Importes de pedidos entregados</small></div>
          <div><dt>Tiempo promedio</dt><dd>{data.tiempo_promedio_minutos === null ? 'Sin datos' : `${data.tiempo_promedio_minutos} min`}</dd><small>{data.entregados_con_tiempo} entregas con tiempo registrado</small></div>
          <div><dt>Cancelaciones</dt><dd>{data.cancelaciones}</dd><small>Pedidos cancelados de esta jornada</small></div>
        </dl>
        <p className="admin-explanation">Los cuatro indicadores consideran pedidos creados en la fecha elegida. Las ventas suman sus importes históricos al estar entregados; el promedio mide desde la creación hasta la entrega registrada.</p>
        {data.entregados_sin_tiempo > 0 && <p role="status">{data.entregados_sin_tiempo} entregas sin hora válida no se incluyen en el promedio.</p>}
        <small>Actualizado: {fecha(data.actualizado_en)} · Se revisa cada 30 segundos.</small>
      </>}
    </section>
    <section className="admin-section" aria-labelledby="kitchen-title">
      <div className="admin-section-heading"><div><h2 id="kitchen-title">Ocupación de cocina</h2><p>Situación actual de la sede, independiente de la fecha de los indicadores.</p></div>
        <button className="secondary-button" disabled={!kitchen || occupancy.loading} onClick={occupancy.retry}>Actualizar cocina</button></div>
      <label className="admin-kitchen-picker">Sede de cocina<select value={kitchen} onChange={e => setKitchen(e.target.value)}><option value="" disabled>Selecciona una sede</option>{options.sedes.map(s => <option key={s.id_sede} value={s.id_sede}>{s.nombre_sede}</option>)}</select></label>
      <EstadoConsulta consulta={occupancy} />
      {!kitchen && <p>No hay sedes registradas.</p>}
      {load && <div className="admin-occupancy">
        <div className="admin-occupancy-title"><strong>{load.en_cocina} pedidos en cocina</strong><span>{load.porcentaje === null ? load.capacidad === 0 ? 'Sin capacidad disponible' : 'Capacidad sin configurar' : `${load.porcentaje}% de ocupación`}</span></div>
        {load.porcentaje !== null && <meter aria-label="Ocupación de cocina" min="0" max="100" value={Math.min(100, load.porcentaje)} aria-valuetext={`${load.porcentaje}% de ocupación`} />}
        <div className="admin-queue-counts"><p><strong>{load.pendientes}</strong> pendientes</p><p><strong>{load.preparando}</strong> en preparación</p><p><strong>{load.capacidad ?? '—'}</strong> capacidad de cocina</p></div>
        {load.saturada && <p role="status" className="admin-capacity-notice">La cocina alcanzó su capacidad configurada.</p>}
        {load.capacidad === null && <p>Configura la capacidad de cocina de esta sede en Administración de Django → Configuraciones de servicio para calcular el porcentaje.</p>}
        <small>Ocupación = (pendientes + preparando) / capacidad × 100. Se revisa cada 15 segundos. Los pedidos en camino ya no cuentan en cocina.</small>
      </div>}
    </section>
  </>
}
