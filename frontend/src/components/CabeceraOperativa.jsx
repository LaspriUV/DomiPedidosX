import marca from '../assets/domipedidos-mark.svg'
import { roleLabel } from '../utils/session.js'

export default function CabeceraOperativa({ user, onLogout }) {
  return (
    <header className="ops-header">
      <a className="ops-brand" href="/personal" aria-label="DomiPedidosX, inicio">
        <img src={marca} alt="" />
        <span>DomiPedidosX</span>
      </a>
      <div className="ops-identity">
        <span>{user.username || user.email}</span>
        <small>
          {roleLabel(user.role)} · {user.sede ? user.sede_nombre || 'Sede asignada' : 'Sin sede asignada'}
        </small>
      </div>
      <button className="ops-logout" type="button" onClick={onLogout}>
        Cerrar sesión
      </button>
    </header>
  )
}
