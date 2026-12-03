import DialogoPedido from '../DialogoPedido.jsx'
import useConsulta from '../../hooks/useConsulta.js'
import { money } from '../../utils/productos.js'

export const fecha = value => new Date(value).toLocaleString('es-CO', { timeZone: 'America/Bogota', dateStyle: 'short', timeStyle: 'short' })
export const query = values => new URLSearchParams(Object.entries(values).filter(([, v]) => v !== '' && v != null)).toString()

export function EstadoConsulta({ consulta }) {
  return <>
    {consulta.error && <div className="admin-error" role="alert">{consulta.error} <button className="secondary-button" onClick={consulta.retry}>Reintentar consulta</button></div>}
    {consulta.loading && <p role="status">Consultando información…</p>}
  </>
}

export function Paginacion({ data, onPage, loading }) {
  if (!data) return null
  return <nav className="admin-pagination" aria-label="Paginación">
    <p role="status">{data.count} {data.count === 1 ? 'resultado' : 'resultados'} · Página {data.pagina} de {data.paginas}</p>
    <div><button className="secondary-button" disabled={loading || data.pagina <= 1} onClick={() => onPage(data.pagina - 1)}>Anterior</button>
      <button className="secondary-button" disabled={loading || data.pagina >= data.paginas} onClick={() => onPage(data.pagina + 1)}>Siguiente</button></div>
  </nav>
}

export function TablaPedidos({ pedidos, onSelect, caption = 'Pedidos encontrados' }) {
  if (!pedidos.length) return <p className="admin-empty" role="status">No hay pedidos que coincidan con la consulta.</p>
  return <div className="admin-table-scroll" role="region" aria-label={caption} tabIndex={0}><table className="admin-table">
    <caption>{caption}</caption><thead><tr>{['Pedido', 'Fecha', 'Cliente', 'Sede', 'Estado', 'Repartidor', 'Zona', 'Total', 'Consulta'].map(h => <th scope="col" key={h}>{h}</th>)}</tr></thead>
    <tbody>{pedidos.map(p => <tr key={p.id_pedido}>
      <th scope="row">#{p.id_pedido}</th><td>{fecha(p.fecha)}</td><td>{p.cliente_nombre}{p.cliente_final && <small>CLIENTE-FINAL</small>}</td>
      <td>{p.sede_nombre}</td><td><span className="admin-state">{p.estado}</span></td><td>{p.repartidor_nombre || 'Sin asignar'}</td>
      <td>{p.zonas.length ? p.zonas.join(', ') : 'Sin zona identificada'}</td><td>{money(p.total)}</td>
      <td><button className="inline-link" onClick={() => onSelect(p.id_pedido)} aria-label={`Ver pedido ${p.id_pedido}`}>Ver detalle</button></td>
    </tr>)}</tbody>
  </table></div>
}

export function DetallePedidoAdmin({ id, onClose }) {
  const consulta = useConsulta(`/management/search/orders/${id}/`)
  const p = consulta.data
  return <DialogoPedido titleId="admin-order-dialog" busy={false} onDismiss={onClose}>
    <div className="admin-dialog"><header><h2 id="admin-order-dialog">Pedido #{id}</h2><button className="secondary-button" onClick={onClose}>Cerrar detalle</button></header>
      <EstadoConsulta consulta={consulta} />
      {p && <>
        <p>{p.sede_nombre} · {fecha(p.fecha_hora_pedido)} · <strong>{p.estado_pedido}</strong></p>
        <dl className="admin-customer-data"><div><dt>Cliente</dt><dd>{p.cliente_nombre}</dd></div><div><dt>Teléfono</dt><dd>{p.telefono_cliente || 'Sin registrar'}</dd></div>
          <div><dt>Entrega</dt><dd>{p.modalidad === 'mostrador' ? 'Recogida en mostrador' : p.direccion_entrega}</dd></div></dl>
        <ul className="review-lines">{p.detalles.map(line => <li key={line.id_linea}><span>{line.cantidad} × {line.nombre_producto}</span><strong>{money(line.subtotal_linea ?? Number(line.precio_unitario_aplicado) * line.cantidad)}</strong></li>)}</ul>
        <p className="admin-order-total">Total: <strong>{money(p.total)}</strong></p>
        {p.notas_cliente && <p>Indicaciones: {p.notas_cliente}</p>}
        <h3>Historial del pedido</h3><ol><li>Recibido · {fecha(p.fecha_hora_pedido)}</li>{p.historial.map((h, i) => <li key={i}>{h.estado} · {fecha(h.fecha)}</li>)}</ol>
      </>}
    </div>
  </DialogoPedido>
}
