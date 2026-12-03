import { useCallback, useEffect, useState } from 'react'
import { api, clearSession, getToken } from './api.js'
import RegistroPanel from './components/RegistroPanel.jsx'
import IniciarSesion from './pages/IniciarSesion.jsx'
import RecuperarContrasena from './pages/RecuperarContrasena.jsx'
import RestablecerContrasena from './pages/RestablecerContrasena.jsx'
import GestionMenu from './pages/GestionMenu.jsx'
import GestionPersonal from './pages/GestionPersonal.jsx'
import MenuPromociones from './pages/MenuPromociones.jsx'
import PanelAdministrativo from './pages/PanelAdministrativo.jsx'
import InicioPersonal from './pages/InicioPersonal.jsx'
import GestionInventario from './pages/GestionInventario.jsx'
import PanelOperador from './pages/PanelOperador.jsx'
import PedidoOperador from './pages/PedidoOperador.jsx'
import PedidosCliente from './pages/PedidosCliente.jsx'
import MiCuenta from './pages/MiCuenta.jsx'
import TableroCocina from './pages/TableroCocina.jsx'
import PedidosRepartidor from './pages/PedidosRepartidor.jsx'
import { homeFor } from './utils/session.js'
import './sprint1.css'
import './sprint3.css'

export default function App() {
  const [path, setPath] = useState(window.location.pathname)
  const [user, setUser] = useState(null)
  const [restoring, setRestoring] = useState(!!getToken())
  const [sessionNotice, setSessionNotice] = useState('')
  const [products, setProducts] = useState([])
  const [categories, setCategories] = useState([])
  const [branches, setBranches] = useState([])
  const [branch, setBranch] = useState('')
  const [loadedBranch, setLoadedBranch] = useState('')
  const [error, setError] = useState('')

  const navigate = useCallback(next => {
    window.history.pushState({}, '', next)
    setPath(next)
    window.scrollTo(0, 0)
  }, [])

  useEffect(() => {
    const back = () => setPath(window.location.pathname)
    const expired = () => {
      setUser(null)
      setBranch('')
      setLoadedBranch('')
      setSessionNotice('Tu sesión venció. Inicia sesión nuevamente.')
      navigate('/login')
    }
    window.addEventListener('popstate', back)
    window.addEventListener('domi:session-expired', expired)
    return () => {
      window.removeEventListener('popstate', back)
      window.removeEventListener('domi:session-expired', expired)
    }
  }, [navigate])

  useEffect(() => {
    if (!getToken()) return
    let current = true
    api('/me/')
      .then(profile => {
        if (current) setUser(profile)
      })
      .catch(() => {
        if (current) {
          clearSession()
          setSessionNotice('No pudimos recuperar tu sesión. Inicia sesión nuevamente.')
        }
      })
      .finally(() => {
        if (current) setRestoring(false)
      })
    return () => {
      current = false
    }
  }, [])

  async function authenticated() {
    const profile = await api('/me/')
    setUser(profile)
    setSessionNotice('')
    setError('')
    navigate(homeFor(profile))
  }

  const customerOrders = user?.role === 'customer' && /^\/mis-pedidos(?:\/\d+)?$/.test(path)
  const viewingMenu =
    !!user && !customerOrders &&
    (user.role === 'customer' || user.can_manage_menu) &&
    path !== '/recuperar-contrasena' &&
    path !== '/restablecer-contrasena' &&
    path !== '/mi-cuenta' &&
    !(user.can_manage_menu && path !== '/menu')

  const branchSessionKey = user?.id ? `domi_sede:${user.id}` : ''
  useEffect(() => {
    if (!viewingMenu) return
    const controller = new AbortController()
    api('/branches/', { auth: false, signal: controller.signal })
      .then(data => {
        setBranches(data)
        const saved = sessionStorage.getItem(branchSessionKey)
        setBranch(old => {
          const selected = old || saved
          return data.some(sede => String(sede.id_sede) === selected) ? selected : String(data[0]?.id_sede || '')
        })
      })
      .catch(err => {
        if (err.name !== 'AbortError') setError(err.message)
      })
    return () => controller.abort()
  }, [viewingMenu, branchSessionKey])

  useEffect(() => {
    if (!viewingMenu || !branch) return
    let current = true
    const controller = new AbortController()

    async function reload() {
      try {
        const [categoryData, productData] = await Promise.all([
          api(`/categories/?sede=${branch}`, { auth: false, signal: controller.signal }),
          api(`/products/?sede=${branch}`, { auth: false, signal: controller.signal }),
        ])
        if (!current) return
        setCategories(categoryData.map(item => ({ id: item.id, name: item.nombre })))
        setProducts(
          productData.map(item => ({
            id: item.id_producto,
            name: item.nombre_producto,
            price: item.precio_venta,
            category_name: item.tipo_de_producto,
            description: item.tiempo_preparacion
              ? `${item.tiempo_preparacion} min de preparación`
              : '',
            image: item.imagen_url,
          }))
        )
        setLoadedBranch(branch)
        setError('')
      } catch (err) {
        if (current && err.name !== 'AbortError') setError(err.message)
      }
    }

    const onStorage = event => {
      if (event.key === 'domi_menu_revision') reload()
    }
    reload()
    const interval = setInterval(reload, 15000)
    window.addEventListener('focus', reload)
    window.addEventListener('storage', onStorage)
    window.addEventListener('domi:menu-updated', reload)
    return () => {
      current = false
      controller.abort()
      clearInterval(interval)
      window.removeEventListener('focus', reload)
      window.removeEventListener('storage', onStorage)
      window.removeEventListener('domi:menu-updated', reload)
    }
  }, [viewingMenu, branch])

  function logout() {
    clearSession()
    setUser(null)
    setBranch('')
    setLoadedBranch('')
    setProducts([])
    setSessionNotice('')
    navigate('/login')
  }

  const isAdmin = user?.role === 'admin'

  function changeBranch(value) {
    const next = String(value)
    if (!branches.some(sede => String(sede.id_sede) === next)) return
    setBranch(next)
    sessionStorage.setItem(branchSessionKey, next)
    setLoadedBranch('')
    setCategories([])
    setProducts([])
    setError('')
  }

  let content
  if (path === '/recuperar-contrasena') {
    content = <RecuperarContrasena navigate={navigate} />
  } else if (path === '/restablecer-contrasena') {
    content = <RestablecerContrasena navigate={navigate} onReset={() => setUser(null)} />
  } else if (restoring) {
    content = (
      <p className="session-loading" role="status">
        Recuperando sesión…
      </p>
    )
  } else if (!user) {
    content =
      path === '/registro' ? (
        <RegistroPanel onAuthenticated={authenticated} navigate={navigate} />
      ) : (
        <IniciarSesion
          onAuthenticated={authenticated}
          navigate={navigate}
          notice={sessionNotice}
        />
      )
  } else if (user.role === 'kitchen') {
    content = <TableroCocina user={user} onLogout={logout} />
  } else if (user.role === 'courier') {
    content = <PedidosRepartidor user={user} onLogout={logout} />
  } else if (user.role !== 'customer' && !user.can_manage_menu) {
    content = <InicioPersonal user={user} onLogout={logout} />
  } else if (isAdmin && path.startsWith('/administracion')) {
    content = <PanelAdministrativo user={user} section={path.split('/')[2]} navigate={navigate} onLogout={logout} />
  } else if (customerOrders) {
    content = <PedidosCliente key={path} orderId={path.split('/')[2]} navigate={navigate} />
  } else if (path === '/mi-cuenta') {
    content = (
      <MiCuenta
        user={user}
        onUpdated={setUser}
        onOrders={user.role === 'customer' ? () => navigate('/mis-pedidos') : undefined}
        onBack={() => navigate(user.can_manage_menu ? '/gestion-menu' : '/menu')}
        onLogout={logout}
      />
    )
  } else if (isAdmin && path === '/gestion-personal') {
    content = (
      <GestionPersonal
        user={user}
        onBack={() => navigate('/gestion-menu')}
        onLogout={logout}
      />
    )
  } else if (user.can_manage_menu && path === '/gestion-inventario') {
    content = (
      <GestionInventario
        user={user}
        onOpenMenu={() => navigate('/gestion-menu')}
        onOpenOperator={() => navigate('/panel-operador')}
        onOpenTeam={isAdmin ? () => navigate('/gestion-personal') : undefined}
        onPreview={() => navigate('/menu')}
        onLogout={logout}
      />
    )
  } else if (user.role === 'operator' && path === '/panel-operador/nuevo-pedido') {
    content = <PedidoOperador user={user} onBack={() => navigate('/panel-operador')} />
  } else if (user.can_manage_menu && path === '/panel-operador') {
    content = (
      <PanelOperador
        user={user}
        onNewOrder={user.role === 'operator' ? () => navigate('/panel-operador/nuevo-pedido') : undefined}
        onOpenMenu={() => navigate('/gestion-menu')}
        onOpenInventory={() => navigate('/gestion-inventario')}
        onOpenTeam={isAdmin ? () => navigate('/gestion-personal') : undefined}
        onLogout={logout}
        onError={setError}
      />
    )
  } else if (user.can_manage_menu && path !== '/menu') {
    content = (
      <GestionMenu
        onOpenAdmin={isAdmin ? () => navigate('/administracion') : undefined}
        onPreview={() => navigate('/menu')}
        onOpenInventory={() => navigate('/gestion-inventario')}
        onOpenOperator={() => navigate('/panel-operador')}
        onOpenTeam={isAdmin ? () => navigate('/gestion-personal') : undefined}
        onLogout={logout}
      />
    )
  } else {
    content = (
      <>
        <div className="customer-toolbar">
          <label>
            Sede
            <select
              aria-label="Sede del menú"
              value={branch}
              onChange={e => changeBranch(e.target.value)}
            >
              <option value="" disabled>
                Selecciona una sede
              </option>
              {branches.map(b => (
                <option key={b.id_sede} value={b.id_sede}>
                  {b.nombre_sede}
                </option>
              ))}
            </select>
          </label>
          {user.can_manage_menu && (
            <button className="secondary-button" onClick={() => navigate('/gestion-menu')}>
              Volver a gestionar menú
            </button>
          )}
          <button className="secondary-button" onClick={logout}>
            Cerrar sesión
          </button>
        </div>
        <MenuPromociones
          products={products}
          categories={categories}
          key={`${user.id}:${branch}`}
          user={user}
          branch={branch}
          onAlternative={changeBranch}
          catalogReady={!!branch && branch === loadedBranch}
          error={error}
          onLogout={logout}
          onAccount={() => navigate('/mi-cuenta')}
          navigate={navigate}
          branchName={branches.find(b => String(b.id_sede) === branch)?.nombre_sede}
        />
      </>
    )
  }

  return <div className="app-shell">{content}</div>
}
