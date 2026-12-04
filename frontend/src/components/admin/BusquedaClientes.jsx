import { useState } from 'react'
import useConsulta from '../../hooks/useConsulta.js'
import { DetallePedidoAdmin, EstadoConsulta, Paginacion, query, TablaPedidos } from './Consultas.jsx'

function HistorialCliente({ id, onBack }) {
  const [page, setPage] = useState(1)
  const [order, setOrder] = useState(null)
  const customer = useConsulta(`/management/search/customers/${id}/`)
  const orders = useConsulta(`/management/search/customers/${id}/orders/?pagina=${page}`)
  const c = customer.data
  return <section aria-labelledby="customer-history-title">
    <button className="secondary-button" onClick={onBack}>Volver a resultados de clientes</button>
    <h3 id="customer-history-title">Datos e historial del cliente</h3>
    <EstadoConsulta consulta={customer} />
    {c && <dl className="admin-customer-data"><div><dt>Nombre</dt><dd>{c.nombre}</dd></div><div><dt>Teléfono</dt><dd>{c.telefono || 'Sin registrar'}{c.extension && ` ext. ${c.extension}`}</dd></div><div><dt>Correo</dt><dd>{c.correo}</dd></div><div><dt>Dirección</dt><dd>{c.direccion || 'Sin registrar'}</dd></div></dl>}
    <EstadoConsulta consulta={orders} />
    {orders.data && <><TablaPedidos pedidos={orders.data.results} onSelect={setOrder} caption="Historial de pedidos del cliente" /><Paginacion data={orders.data} onPage={setPage} loading={orders.loading} /></>}
    {order && <DetallePedidoAdmin id={order} onClose={() => setOrder(null)} />}
  </section>
}

export default function BusquedaClientes() {
  const [text, setText] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [customer, setCustomer] = useState(null)
  const consulta = useConsulta(customer ? null : `/management/search/customers/?${query({ q: search, pagina: page })}`)
  return <section className="admin-section" aria-labelledby="search-customers-title">
    <h2 id="search-customers-title">Consulta de clientes</h2>
    {customer ? <HistorialCliente key={customer} id={customer} onBack={() => setCustomer(null)} /> : <>
      <p>Busca por nombre, teléfono o correo y consulta sus pedidos históricos.</p>
      <form className="admin-customer-search" onSubmit={e => { e.preventDefault(); setSearch(text.trim()); setPage(1) }}>
        <label>Nombre, teléfono o correo<input type="search" value={text} maxLength={100} onChange={e => setText(e.target.value)} /></label>
        <button className="primary-button" type="submit">Buscar clientes</button><button type="button" className="secondary-button" onClick={() => { setText(''); setSearch(''); setPage(1) }}>Limpiar búsqueda</button>
      </form>
      <EstadoConsulta consulta={consulta} />
      {consulta.data && <>
        {consulta.data.results.length ? <div className="admin-table-scroll" role="region" aria-label="Clientes encontrados" tabIndex={0}><table className="admin-table"><caption>Clientes encontrados</caption>
          <thead><tr><th scope="col">Nombre</th><th scope="col">Teléfono</th><th scope="col">Correo</th><th scope="col">Consulta</th></tr></thead>
          <tbody>{consulta.data.results.map(c => <tr key={c.id_cliente}><th scope="row">{c.nombre}</th><td>{c.telefono || 'Sin registrar'}</td><td>{c.correo}</td><td><button className="inline-link" onClick={() => setCustomer(c.id_cliente)} aria-label={`Ver historial de ${c.nombre}`}>Ver historial</button></td></tr>)}</tbody>
        </table></div> : <p className="admin-empty" role="status">No hay clientes que coincidan con la búsqueda.</p>}
        <Paginacion data={consulta.data} onPage={setPage} loading={consulta.loading} />
      </>}
    </>}
  </section>
}
