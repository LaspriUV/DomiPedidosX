import { useState } from 'react'
import useConsulta from '../../hooks/useConsulta.js'
import { DetallePedidoAdmin, EstadoConsulta, Paginacion, query, TablaPedidos } from './Consultas.jsx'

const empty = { desde: '', hasta: '', sede: '', estado: '', repartidor: '', zona: '', q: '' }
export default function BusquedaPedidos({ options }) {
  const [form, setForm] = useState(empty)
  const [filters, setFilters] = useState(empty)
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState(null)
  const [error, setError] = useState('')
  const consulta = useConsulta(`/management/search/orders/?${query({ ...filters, pagina: page })}`)
  const change = (key, value) => setForm(old => ({ ...old, [key]: value, ...(key === 'sede' ? { zona: '' } : {}) }))
  function submit(event) {
    event.preventDefault()
    if (form.desde && form.hasta && form.desde > form.hasta) { setError('La fecha final debe ser igual o posterior a la inicial.'); return }
    setError(''); setFilters({ ...form }); setPage(1)
  }
  return <section className="admin-section" aria-labelledby="search-orders-title">
    <h2 id="search-orders-title">Búsqueda avanzada de pedidos</h2><p>Combina los filtros para consultar pedidos de cualquier estado.</p>
    <form className="admin-filters" onSubmit={submit}>
      <label>Desde<input type="date" value={form.desde} onChange={e => change('desde', e.target.value)} /></label>
      <label>Hasta<input type="date" min={form.desde || undefined} value={form.hasta} onChange={e => change('hasta', e.target.value)} /></label>
      <label>Sede<select value={form.sede} onChange={e => change('sede', e.target.value)}><option value="">Todas las sedes</option>{options.sedes.map(s => <option key={s.id_sede} value={s.id_sede}>{s.nombre_sede}</option>)}</select></label>
      <label>Estado<select value={form.estado} onChange={e => change('estado', e.target.value)}><option value="">Todos los estados</option>{options.estados.map(s => <option key={s}>{s}</option>)}</select></label>
      <label>Repartidor<select value={form.repartidor} onChange={e => change('repartidor', e.target.value)}><option value="">Todos los repartidores</option>{options.repartidores.map(r => <option key={r.id} value={r.id}>{r.nombre}</option>)}</select></label>
      <label>Zona de entrega<select value={form.zona} onChange={e => change('zona', e.target.value)}><option value="">Todas las zonas</option>{options.zonas.filter(z => !form.sede || String(z.sede_id) === form.sede).map(z => <option key={z.id} value={z.id}>{z.nombre}{!z.activa ? ' (inactiva)' : ''}</option>)}</select></label>
      <label>Número de pedido<input value={form.q} maxLength={30} placeholder="Ej. 123 o DX-0123" onChange={e => change('q', e.target.value)} /></label>
      <div className="admin-filter-actions"><button className="primary-button" type="submit">Aplicar filtros</button><button className="secondary-button" type="button" onClick={() => { setForm(empty); setFilters(empty); setPage(1); setError('') }}>Limpiar filtros</button></div>
    </form>
    <p className="admin-explanation">Las fechas usan hora de Colombia e incluyen ambos días. La zona se calcula con el punto de entrega guardado y la configuración actual de cobertura.</p>
    {error && <p role="alert" className="admin-error">{error}</p>}
    <EstadoConsulta consulta={consulta} />
    {consulta.data && <><TablaPedidos pedidos={consulta.data.results} onSelect={setSelected} /><Paginacion data={consulta.data} loading={consulta.loading} onPage={setPage} /></>}
    {selected && <DetallePedidoAdmin id={selected} onClose={() => setSelected(null)} />}
  </section>
}
