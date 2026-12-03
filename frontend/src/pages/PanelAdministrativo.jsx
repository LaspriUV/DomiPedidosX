import CabeceraOperativa from '../components/CabeceraOperativa.jsx'
import ResumenAdministrativo from '../components/admin/ResumenAdministrativo.jsx'
import BusquedaPedidos from '../components/admin/BusquedaPedidos.jsx'
import BusquedaClientes from '../components/admin/BusquedaClientes.jsx'
import { EstadoConsulta } from '../components/admin/Consultas.jsx'
import useConsulta from '../hooks/useConsulta.js'
import './operaciones.css'
import '../sprint4.css'

export default function PanelAdministrativo({ user, section = '', navigate, onLogout }) {
  const options = useConsulta('/management/search/options/')
  const current = ['pedidos', 'clientes'].includes(section) ? section : ''
  return <div className="admin-shell">
    <CabeceraOperativa user={user} onLogout={onLogout} />
    <main className="admin-main"><header className="admin-title"><div><p className="login-kicker">ADMINISTRACIÓN</p><h1>Panel administrativo</h1><p>El estado de tu operación, en un solo lugar.</p></div>
      <button className="secondary-button" onClick={() => navigate('/gestion-menu')}>Gestionar menú e inventario</button></header>
      <nav className="admin-navigation" aria-label="Secciones de administración">{[['', 'Resumen'], ['pedidos', 'Pedidos'], ['clientes', 'Clientes']].map(([id, label]) =>
        <button key={id} aria-current={current === id ? 'page' : undefined} onClick={() => navigate(id ? `/administracion/${id}` : '/administracion')}>{label}</button>)}</nav>
      <EstadoConsulta consulta={options} />
      {options.data && (current === 'pedidos' ? <BusquedaPedidos options={options.data} /> : current === 'clientes' ? <BusquedaClientes /> : <ResumenAdministrativo options={options.data} />)}
    </main>
  </div>
}
