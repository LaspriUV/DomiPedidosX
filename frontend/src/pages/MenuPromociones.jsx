import { useEffect, useMemo, useRef, useState } from 'react'
import ImagenProducto from '../components/ImagenProducto.jsx'
import CarritoCliente from '../components/CarritoCliente.jsx'
import useHorarioSede from '../hooks/useHorarioSede.js'
import { guardarCarrito, leerCarrito } from '../utils/carrito.js'
import { textoHorario } from '../utils/horario.js'
import { money } from '../utils/productos.js'
import '../pedidos-cliente.css'

const MenuPromociones = ({ products, categories, user, branch, branchName, catalogReady, error, navigate, onAccount, onLogout, onAlternative }) => {
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('all')
  const customer = user.role === 'customer'
  const cartKey = customer && branch && user.id ? `domi_carrito:${user.id}:${branch}` : null
  const [cart, setCart] = useState(() => leerCarrito(cartKey))
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const cartHeading = useRef(null)
  const { horario, error: horarioError, cargando: cargandoHorario } = useHorarioSede(customer ? branch : null)
  const pedidoHabilitado = !customer || horario?.esta_abierta === true
  const textoServicio = horario ? `Horario de servicio: ${textoHorario(horario)}` : ''
  const mensajeHorario = horarioError
    ? 'No se pudo consultar el horario de la sede; los pedidos están deshabilitados.'
    : cargandoHorario
      ? 'Consultando el horario de atención…'
      : horario?.esta_abierta
        ? `Pedidos habilitados. ${textoServicio}`
        : horario
          ? `La sede está fuera de horario. ${textoServicio}`
          : 'Selecciona una sede para consultar el horario de atención.'

  useEffect(() => { guardarCarrito(cartKey, cart) }, [cartKey, cart])
  useEffect(() => {
    if (!catalogReady) return
    const ids = new Set(products.map(p => String(p.id)))
    const missing = Object.keys(cart).filter(id => !ids.has(id))
    if (!missing.length) return
    setCart(current => Object.fromEntries(Object.entries(current).filter(([id]) => ids.has(id))))
    setNotice('Retiramos de tu pedido los productos que ya no aparecen en el menú de esta sede.')
  }, [catalogReady, products, cart])

  function changeQuantity(product, cantidad) {
    if (busy || !pedidoHabilitado) return
    setCart(current => {
      const next = { ...current }
      if (cantidad <= 0) delete next[product.id]
      else next[product.id] = { nota: '', ...next[product.id], cantidad: Math.min(20, cantidad) }
      return next
    })
    setNotice(cantidad <= 0 ? `${product.name} se retiró del pedido.` : `${product.name} · ${cantidad} en tu pedido.`)
  }

  function clearCart() {
    guardarCarrito(cartKey, {})
    setCart({})
  }

  const filteredProducts = useMemo(() => products.filter(product => {
    const matchesQuery = product.name.toLowerCase().includes(query.toLowerCase())
    const matchesCategory = category === 'all' || product.category_name === category
    return matchesQuery && matchesCategory
  }), [products, query, category])

  return <section className="menu-page">
    <aside className="menu-sidebar">
      <div className="menu-sidebar-brand"><span className="brand-mark">D</span>DomiPedidos<span className="brand-x">X</span></div>
      <span className="menu-sidebar-label">02 / CLIENTE</span>
      {customer && <button className="menu-nav active" onClick={() => cartHeading.current?.focus()}>⌁ <span>Menú</span></button>}
      {customer && <button className="menu-nav" onClick={() => navigate('/mis-pedidos')}>▤ <span>Mis pedidos</span></button>}
      <button className="menu-nav" onClick={onAccount}>♙ <span>Mi cuenta</span></button>
      <div className="menu-sidebar-info">
        <strong>{branchName || 'Selecciona una sede'}</strong>
        
        <p>Tu pizza favorita, donde estés.</p>
      </div>
      <button className="menu-logout" onClick={onLogout}>Cerrar sesión</button>
    </aside>

    <div className="menu-main">
      <div className="menu-page-top"><span>02 / CLIENTE · MENÚ</span></div>
      <div className="menu-heading"><div><h1>¿Qué se te antoja hoy?</h1><p>Recién hecha, a tu gusto y hasta tu puerta.</p></div><span className="menu-user">Hola, cliente · ¿Necesitas ayuda?</span></div>
      <div className="menu-delivery"><strong>{customer ? 'Entregar en casa' : 'Vista previa del menú'}</strong><span>{customer && user.direccion_residencia}</span><b>{branchName || 'Selecciona una sede'}</b></div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {customer && (
        <p className={horarioError || (horario && !horario.esta_abierta) ? 'service-hours-closed' : 'service-hours-status'}
          role={horarioError ? 'alert' : 'status'}>
          {mensajeHorario}
        </p>
      )}
      <div className={customer ? 'menu-content-grid' : 'menu-preview-grid'}>
        <div>
          <div className="menu-promo-hero"><div><span>RECIÉN HECHA. CERCA DE TI.</span><h2>Una buena pizza cambia tu día.</h2><p>Masa artesanal y tus ingredientes favoritos.</p></div><div className="menu-pizza-art">🍕</div></div>
          <h2 className="menu-section-title">Menú de la sede</h2>
          <input aria-label="Buscar por nombre de producto" className="menu-search" value={query} onChange={event => setQuery(event.target.value)} placeholder="⌕  Buscar por nombre de producto" />
          <div className="menu-filters"><button className={category === 'all' ? 'selected' : ''} onClick={() => setCategory('all')}>Todo</button>{categories.map(item => <button key={item.id} className={category === item.name ? 'selected' : ''} onClick={() => setCategory(item.name)}>{item.name}</button>)}</div>
          <div className="menu-results">{filteredProducts.length} productos · Filtra según tu búsqueda</div>
          {!catalogReady && !error && <p role="status">Cargando el menú…</p>}
          {catalogReady && !filteredProducts.length && <p role="status">No hay productos disponibles con estos filtros.</p>}
          <div className="menu-products">{filteredProducts.map(product => {
            const quantity = cart[product.id]?.cantidad || 0
            return <article key={product.id}>
              <div className="menu-product-image"><ImagenProducto src={product.image} name={product.name} /></div>
              <div>
                <h3>{product.name}</h3><p>{product.description}</p><strong>{money(product.price)}</strong>
                {customer && <button aria-label={`Agregar ${product.name}`} disabled={!catalogReady || !pedidoHabilitado || busy || quantity >= 20} onClick={() => changeQuantity(product, quantity + 1)}>＋</button>}
              </div>
            </article>
          })}</div>
        </div>
        {customer && <CarritoCliente
          headingRef={cartHeading} user={user} branch={branch} products={products} cart={cart}
          catalogReady={catalogReady} notice={notice} busy={busy} onBusy={setBusy} navigate={navigate}
          orderingAllowed={pedidoHabilitado} scheduleMessage={mensajeHorario}
          onAlternative={onAlternative}
          onQuantity={changeQuantity} onClear={clearCart}
          onNote={(id, nota) => setCart(current => ({ ...current, [id]: { ...current[id], nota } }))}
        />}
      </div>
    </div>
  </section>
}

export default MenuPromociones
