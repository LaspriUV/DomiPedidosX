import { useEffect, useRef, useState } from 'react'
import { api, validateCoverage } from '../api.js'
import { importeLinea } from '../utils/carrito.js'
import { money } from '../utils/productos.js'
import DialogoPedido from './DialogoPedido.jsx'
import ImagenProducto from './ImagenProducto.jsx'
import AvisoDisponibilidad from './AvisoDisponibilidad.jsx'
import useDisponibilidadPedido from '../hooks/useDisponibilidadPedido.js'

export default function CarritoCliente({ headingRef, user, branch, products, cart, catalogReady,
  notice, busy, onBusy, onQuantity, onNote, onClear, navigate, orderingAllowed, scheduleMessage, onAlternative }) {
  const [review, setReview] = useState(false)
  const [address, setAddress] = useState(user?.direccion_residencia || '')
  const [payment, setPayment] = useState('efectivo')
  const [error, setError] = useState('')
  const [latitude, setLatitude] = useState(user?.latitud ?? '')
  const [longitude, setLongitude] = useState(user?.longitud ?? '')
  const [needsLocation, setNeedsLocation] = useState(false)
  const [locating, setLocating] = useState(false)
  const [coverage, setCoverage] = useState(null)
  const [checkingCoverage, setCheckingCoverage] = useState(false)
  const geoRequest = useRef(0)
  const submitting = useRef(false)
  const mounted = useRef(false)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false; geoRequest.current += 1 }
  }, [])

  const hasLat = String(latitude).trim() !== ''
  const hasLon = String(longitude).trim() !== ''
  const validCoordinates = hasLat && hasLon && Number.isFinite(Number(latitude)) && Number.isFinite(Number(longitude)) && Math.abs(Number(latitude)) <= 90 && Math.abs(Number(longitude)) <= 180
  const location = validCoordinates ? { latitud_entrega: Number(latitude).toFixed(6), longitud_entrega: Number(longitude).toFixed(6) } : {}
  const validationError = !address.trim() ? 'Escribe una dirección de entrega.'
    : (hasLat || hasLon) && !validCoordinates ? 'Revisa la ubicación: latitud entre −90 y 90 y longitud entre −180 y 180.' : ''
  const availability = useDisponibilidadPedido(review, { sede: Number(branch), direccion_entrega: address.trim(), ...location }, validationError)

  useEffect(() => {
    if (availability.result?.requiere_ubicacion) setNeedsLocation(true)
  }, [availability.result])

  useEffect(() => {
    if (!review || !branch || !validCoordinates) {
      setCoverage(null)
      setCheckingCoverage(false)
      return
    }
    let active = true
    setCheckingCoverage(true)
    validateCoverage({
      sede: Number(branch),
      latitud: Number(latitude),
      longitud: Number(longitude),
    })
      .then(res => { if (active) setCoverage(res) })
      .catch(() => { if (active) setCoverage(null) })
      .finally(() => { if (active) setCheckingCoverage(false) })
    return () => { active = false }
  }, [review, branch, validCoordinates, latitude, longitude])

  function changeAddress(value) {
    setAddress(value)
    // Las coordenadas verificadas corresponden a la dirección anterior.
    setLatitude('')
    setLongitude('')
    setError('')
    geoRequest.current += 1
    setLocating(false)
  }

  function locate() {
    if (!navigator.geolocation) { setError('Tu navegador no ofrece ubicación. Puedes escribir las coordenadas de entrega.'); return }
    const attempt = ++geoRequest.current
    setLocating(true)
    setError('')
    navigator.geolocation.getCurrentPosition(position => {
      if (!mounted.current || attempt !== geoRequest.current) return
      setLatitude(position.coords.latitude.toFixed(6))
      setLongitude(position.coords.longitude.toFixed(6))
      setLocating(false)
    }, () => {
      if (!mounted.current || attempt !== geoRequest.current) return
      setLocating(false)
      setError('No pudimos obtener tu ubicación. Permite el acceso o escribe las coordenadas de entrega.')
    }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 })
  }

  const lines = products.filter(p => cart[p.id]).map(product => ({ product, ...cart[product.id] }))
  const units = lines.reduce((sum, line) => sum + line.cantidad, 0)
  const subtotal = lines.reduce((cents, { product, cantidad }) =>
    cents + Math.round(Number(product.price) * 100) * cantidad, 0) / 100
  const rawDeliveryFee = Number(coverage?.tarifa_domicilio ?? availability.result?.tarifa_domicilio ?? 0)
  const deliveryFee = Number.isFinite(rawDeliveryFee) ? rawDeliveryFee : 0
  const estimatedMinutes = coverage?.tiempo_estimado_minutos ?? availability.result?.tiempo_estimado_minutos ?? null
  const outOfCoverage = coverage?.en_cobertura === false
  const total = Math.round((subtotal + deliveryFee) * 100) / 100
  const notes = lines.filter(line => (line.nota || '').trim())
    .map(line => `${line.product.name}: ${(line.nota || '').trim()}`).join('\n')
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
    if (
      availability.checking ||
      availability.error ||
      !availability.result?.disponible ||
      locating ||
      checkingCoverage ||
      outOfCoverage
    ) return
    submitting.current = true
    onBusy(true)
    setError('')
    try {
      const created = await api('/orders/', {
        method: 'POST',
        body: JSON.stringify({
          sede: Number(branch),
          direccion_entrega: address.trim(),
          metodo_pago: payment,
          ...location,
          notas_cliente: notes,
          items: lines.map(({ product, cantidad }) => ({ producto_id: product.id, cantidad })),
        }),
      })
      onClear()
      setReview(false)
      if (navigate) {
        // Ajusta esta ruta si tu router usa otro path (ej. /pedidos/${created.id})
        navigate(created?.id ? `/orders/${created.id}` : '/orders')
      }
    } catch (err) {
      if (mounted.current) {
        if (err.fields?.codigo === 'FUERA_DE_COBERTURA') {
          setNeedsLocation(true)
          const dist = err.fields.distancia_km != null ? ` (${err.fields.distancia_km} km)` : ''
          setError(`${err.fields.detail || err.message}${dist}`)
        } else if (err.fields?.disponible === false && err.fields?.codigo) {
          availability.reject(err.fields)
        } else {
          setError(err.message)
        }
      }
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
          <input value={nota ?? ''} maxLength={180} disabled={busy || !orderingAllowed} placeholder="Ej. sin cebolla" onChange={event => onNote(product.id, event.target.value)} />
        </label>
      </div>
    )}
    {tooLong && <p role="alert" className="field-error">Acorta las indicaciones. El máximo para todo el pedido es de 500 caracteres, incluidos los nombres de los productos.</p>}
    <dl className="order-prices">
      <div><dt>Subtotal</dt><dd>{money(subtotal)}</dd></div>
      <div>
        <dt>{deliveryFee > 0 ? 'Domicilio' : 'Domicilio incluido'}</dt>
        <dd>{money(deliveryFee)}</dd>
      </div>
      <div className="order-total"><dt>Total</dt><dd>{money(total)}</dd></div>
    </dl>
    <button className="primary-button full" disabled={!units || !catalogReady || !orderingAllowed || tooLong} onClick={() => { setError(''); setReview(true) }}>Continuar pedido</button>
    {review && <DialogoPedido titleId="revisar-pedido" busy={busy} onDismiss={() => setReview(false)}>
      <h2 id="revisar-pedido">Confirma tu pedido</h2>
      <p>{[user?.nombres, user?.apellidos].filter(Boolean).join(' ') || user?.username}{user?.telefono && ` · ${user.telefono}`}</p>
      <ul className="review-lines">{lines.map(({ product, cantidad }) => <li key={product.id}>{cantidad} × {product.name} <strong>{money(importeLinea(product.price, cantidad))}</strong></li>)}</ul>
      {notes && <p className="order-notes">{notes}</p>}
      <form onSubmit={confirm} aria-busy={busy}>
        <fieldset disabled={busy}>
          {!orderingAllowed && <p role="status" className="service-hours-closed">{scheduleMessage}</p>}
          <label>Dirección de entrega
            <input value={address} onChange={event => changeAddress(event.target.value)} required maxLength={150} autoComplete="street-address" />
          </label>
          {needsLocation && <section className="delivery-location" aria-label="Ubicación de entrega">
            <p>Indica el punto exacto de esta dirección para verificar si podemos entregar allí.</p>
            <button type="button" className="secondary-button" onClick={locate} disabled={locating}>{locating ? 'Obteniendo ubicación…' : 'Usar mi ubicación actual'}</button>
            <p className="location-help">Usa tu ubicación actual solo si estás en la dirección de entrega. También puedes copiar las coordenadas de ese punto desde tu aplicación de mapas.</p>
            <div className="delivery-coordinates">
              <label>Latitud de entrega<input type="number" step="any" min="-90" max="90" value={latitude} onChange={e => { geoRequest.current += 1; setLocating(false); setLatitude(e.target.value) }} /></label>
              <label>Longitud de entrega<input type="number" step="any" min="-180" max="180" value={longitude} onChange={e => { geoRequest.current += 1; setLocating(false); setLongitude(e.target.value) }} /></label>
            </div>
          </section>}
          {checkingCoverage && <p role="status">Verificando zona de cobertura…</p>}
          {coverage && coverage.en_cobertura && (
            <p role="status" className="coverage-ok">
              Cobertura confirmada{coverage.zona_nombre ? ` (${coverage.zona_nombre})` : ''}
              {estimatedMinutes ? ` · Tiempo estimado: ${estimatedMinutes} min` : ''}
              {deliveryFee > 0 ? ` · Domicilio: ${money(deliveryFee)}` : ' · Domicilio gratis'}
            </p>
          )}
          {outOfCoverage && (
            <p role="alert" className="error-message">
              {coverage.mensaje}
              {coverage.distancia_km != null && ` (Distancia aprox.: ${coverage.distancia_km} km)`}
            </p>
          )}
          <AvisoDisponibilidad {...availability} onRetry={availability.retry} onAlternative={onAlternative} busy={busy} />
          <label>Medio de pago simulado
            <select value={payment} onChange={event => setPayment(event.target.value)}>
              <option value="efectivo">Efectivo</option><option value="tarjeta">Tarjeta</option><option value="transferencia">Transferencia</option>
            </select>
          </label>
          <p>
            <strong>
              {deliveryFee > 0 ? `Total (incluye domicilio de ${money(deliveryFee)})` : 'Total con domicilio incluido'} · {money(total)}
            </strong>
          </p>
          {error && <p role="alert" className="error-message">{error}</p>}
          {!units && <p role="alert">Los productos seleccionados ya no están disponibles.</p>}
          <div className="form-actions">
            <button type="button" className="secondary-button" onClick={() => setReview(false)}>Volver al carrito</button>
            <button
              className="primary-button"
              disabled={!units || !catalogReady || !orderingAllowed || tooLong || availability.checking || !!availability.error || !availability.result?.disponible || locating || checkingCoverage || outOfCoverage}
            >
              {busy ? 'Confirmando…' : 'Confirmar pedido'}
            </button>
          </div>
        </fieldset>
      </form>
    </DialogoPedido>}
  </aside>
}