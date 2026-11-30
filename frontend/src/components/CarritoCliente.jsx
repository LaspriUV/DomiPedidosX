import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { importeLinea } from '../utils/carrito.js'
import { money } from '../utils/productos.js'
import DialogoPedido from './DialogoPedido.jsx'
import ImagenProducto from './ImagenProducto.jsx'

export default function CarritoCliente({ headingRef, user, branch, products, cart, catalogReady,
  notice, busy, onBusy, onQuantity, onNote, onClear, navigate, orderingAllowed, scheduleMessage }) {
  const [review, setReview] = useState(false)
  const [address, setAddress] = useState(user.direccion_residencia || '')
  const [payment, setPayment] = useState('efectivo')
  const [error, setError] = useState('')
  const submitting = useRef(false)
  const mounted = useRef(false)
  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  const lines = products.filter(p => cart[p.id]).map(product => ({ product, ...cart[product.id] }))
  const units = lines.reduce((sum, line) => sum + line.cantidad, 0)
  const subtotal = lines.reduce((cents, { product, cantidad }) =>
    cents + Math.round(Number(product.price) * 100) * cantidad, 0) / 100
  const notes = lines.filter(line => line.nota.trim())
    .map(line => `${line.product.name}: ${line.nota.trim()}`).join('\n')
  const tooLong = notes.length > 500

  async function confirm(event) {
    event.preventDefault()
    if (submitting.current || !catalogReady || !orderingAllowed || !units || tooLong) {
      if (!orderingAllowed) setError(scheduleMessage)
      return
    }
    if (!address.trim()) {
      setError('Escribe una dirección de entrega.')
      return
    }
    submitting.current = true
    onBusy(true)
    setError('')
    try {
      const created = await api('/orders/', {
        method: 'POST',
        body: JSON.stringify({
          sede: Number(branch), direccion_entrega: address.trim(), metodo_pago: payment,
          notas_cliente: notes,
          items: lines.map(({ product, cantidad }) => ({ producto_id: product.id, cantidad })),
        }),
      })
      onClear()
      if (mounted.current) navigate(`/mis-pedidos/${created.id_pedido}`)
    } catch (err) {
      if (mounted.current) setError(err.message)
    } finally {
      submitting.current = false
      if (mounted.current) onBusy(false)
    }
  }

  return <aside className="menu-order-summary customer-cart" aria-labelledby="mi-pedido">
    <h2 id="mi-pedido" ref={headingRef} tabIndex={-1}>Mi pedido <span>· {units} {units === 1 ? 'unidad' : 'unidades'}</span></h2>
    <p className="sr-only" role="status">{notice}</p>
    {!catalogReady && <p>Esperando el menú de la sede…</p>}
    {catalogReady && !units && <p className="menu-empty-order">Aún no has agregado productos.</p>}
    {lines.map(({ product, cantidad, nota }) =>
      <div className="cart-line" key={product.id}>
        <div className="cart-item">
          <div className="cart-image"><ImagenProducto src={product.image} name={product.name} /></div>
          <div className="cart-item-copy">
            <strong>{product.name}</strong><small>{money(product.price)} c/u</small>
          </div>
          <strong>{money(importeLinea(product.price, cantidad))}</strong>
        </div>
        <div className="cart-quantity">
          <button disabled={busy || !orderingAllowed} aria-label={`Quitar una unidad de ${product.name}`} onClick={() => onQuantity(product, cantidad - 1)}>−</button>
          <span aria-label="Cantidad">{cantidad}</span>
          <button disabled={busy || !orderingAllowed || cantidad >= 20} aria-label={`Agregar una unidad de ${product.name}`} onClick={() => onQuantity(product, cantidad + 1)}>+</button>
          <button className="cart-remove" disabled={busy || !orderingAllowed} aria-label={`Eliminar ${product.name} del carrito`} onClick={() => onQuantity(product, 0)}>Quitar</button>
        </div>
        <label className="cart-note">Indicaciones para {product.name}
          <input value={nota} maxLength={180} disabled={busy || !orderingAllowed} placeholder="Ej. sin cebolla" onChange={event => onNote(product.id, event.target.value)} />
        </label>
      </div>
    )}
    {tooLong && <p role="alert" className="field-error">Acorta las indicaciones. El máximo para todo el pedido es de 500 caracteres, incluidos los nombres de los productos.</p>}
    <dl className="order-prices">
      <div><dt>Subtotal</dt><dd>{money(subtotal)}</dd></div>
      <div><dt>Domicilio incluido</dt><dd>{money(0)}</dd></div>
      <div className="order-total"><dt>Total</dt><dd>{money(subtotal)}</dd></div>
    </dl>
    <button className="primary-button full" disabled={!units || !catalogReady || !orderingAllowed || tooLong} onClick={() => { setError(''); setReview(true) }}>Continuar pedido</button>
    {review && <DialogoPedido titleId="revisar-pedido" busy={busy} onDismiss={() => setReview(false)}>
      <h2 id="revisar-pedido">Confirma tu pedido</h2>
      <p>{[user.nombres, user.apellidos].filter(Boolean).join(' ') || user.username}{user.telefono && ` · ${user.telefono}`}</p>
      <ul className="review-lines">{lines.map(({ product, cantidad }) => <li key={product.id}>{cantidad} × {product.name} <strong>{money(importeLinea(product.price, cantidad))}</strong></li>)}</ul>
      {notes && <p className="order-notes">{notes}</p>}
      <form onSubmit={confirm} aria-busy={busy}>
        <fieldset disabled={busy}>
          {!orderingAllowed && <p role="status" className="service-hours-closed">{scheduleMessage}</p>}
          <label>Dirección de entrega
            <input value={address} onChange={event => setAddress(event.target.value)} required maxLength={150} autoComplete="street-address" />
          </label>
          <label>Medio de pago simulado
            <select value={payment} onChange={event => setPayment(event.target.value)}>
              <option value="efectivo">Efectivo</option><option value="tarjeta">Tarjeta</option><option value="transferencia">Transferencia</option>
            </select>
          </label>
          <p><strong>Total con domicilio incluido · {money(subtotal)}</strong></p>
          {error && <p role="alert" className="error-message">{error}</p>}
          {!units && <p role="alert">Los productos seleccionados ya no están disponibles.</p>}
          <div className="form-actions">
            <button type="button" className="secondary-button" onClick={() => setReview(false)}>Volver al carrito</button>
            <button className="primary-button" disabled={!units || !catalogReady || !orderingAllowed || tooLong}>{busy ? 'Confirmando…' : 'Confirmar pedido'}</button>
          </div>
        </fieldset>
      </form>
    </DialogoPedido>}
  </aside>
}
