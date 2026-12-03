import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import useHorarioSede from '../hooks/useHorarioSede.js'
import ImagenProducto from '../components/ImagenProducto.jsx'
import { textoHorario } from '../utils/horario.js'
import { money, visibleProducts } from '../utils/productos.js'
import './pedido-operador.css'

const pagos = { efectivo: 'Efectivo', tarjeta: 'Tarjeta', transferencia: 'Transferencia' }
const CLIENTE_FINAL_ID = 'cliente-final'
const cantidades = Array.from({ length: 20 }, (_, index) => index + 1)
const importeCentavos = (producto, unidades) => Math.round(Number(producto.precio_venta) * 100) * unidades

export default function PedidoOperador({ user, onBack }) {
  const { horario, error: errorHorario, cargando: cargandoHorario } = useHorarioSede(user.sede)
  const [clientes, setClientes] = useState([])
  const [productos, setProductos] = useState([])
  const [sede, setSede] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [errorCarga, setErrorCarga] = useState('')
  const [revision, setRevision] = useState(0)
  const [cliente, setCliente] = useState('')
  const [contactoNombre, setContactoNombre] = useState('')
  const [contactoTelefono, setContactoTelefono] = useState('')
  const [modalidad, setModalidad] = useState('mostrador')
  const [direccion, setDireccion] = useState('')
  const [latitud, setLatitud] = useState('')
  const [longitud, setLongitud] = useState('')
  const [requiereUbicacion, setRequiereUbicacion] = useState(false)
  const [notas, setNotas] = useState('')
  const [pago, setPago] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const [seleccion, setSeleccion] = useState({})
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const [recibo, setRecibo] = useState(null)
  const envioEnCurso = useRef(false)
  const titulo = useRef(null)

  useEffect(() => { if (recibo) titulo.current?.focus() }, [recibo])

  useEffect(() => {
    if (!user.sede) return
    const controller = new AbortController()
    const { signal } = controller
    setCargando(true)
    setErrorCarga('')
    Promise.all([
      api('/management/branches/', { signal }),
      api('/customers/', { signal }),
      api(`/products/?sede=${user.sede}`, { auth: false, signal }),
    ])
      .then(([sedes, registros, menu]) => {
        if (signal.aborted) return
        const asignada = sedes.find(item => String(item.id_sede) === String(user.sede))
        if (!asignada) throw new Error('No se encontró la sede asignada a tu cuenta.')
        setSede(asignada)
        setClientes(registros)
        setProductos(menu)
      })
      .catch(err => { if (!signal.aborted) setErrorCarga(err.message) })
      .finally(() => { if (!signal.aborted) setCargando(false) })
    return () => controller.abort()
  }, [user.sede, revision])

  const lineas = productos.filter(p => seleccion[p.id_producto])
  const esClienteFinal = cliente === CLIENTE_FINAL_ID
  const subtotal = lineas.reduce((suma, p) => suma + importeCentavos(p, seleccion[p.id_producto]), 0) / 100
  const visibles = visibleProducts(productos, busqueda)
  const clienteActual = clientes.find(c => String(c.id) === cliente)
  const pedidoHabilitado = horario?.esta_abierta === true
  const mensajeHorario = errorHorario
    ? 'No se pudo consultar el horario de la sede; los pedidos están deshabilitados.'
    : cargandoHorario
      ? 'Consultando el horario de atención…'
      : horario?.esta_abierta
        ? `Pedidos habilitados. Horario: ${textoHorario(horario)}`
        : horario
          ? `La sede está fuera de horario. Horario: ${textoHorario(horario)}`
          : 'No se pudo confirmar que la sede esté abierta.'

  function elegirCliente(id) {
    setLatitud('')
    setLongitud('')
    setCliente(id)
    if (id === CLIENTE_FINAL_ID) {
      setDireccion('')
      setContactoNombre('')
      setContactoTelefono('')
      return
    }
    const datos = clientes.find(c => String(c.id) === id)
    setDireccion(datos?.direccion_residencia || '')
    setContactoNombre('')
    setContactoTelefono('')
  }

  function cambiarCantidad(id, cantidad) {
    setSeleccion(prev => ({ ...prev, [id]: cantidad }))
    setError('')
  }

  function nuevoPedido() {
    setLatitud('')
    setLongitud('')
    setRequiereUbicacion(false)
    setRecibo(null)
    setCliente('')
    setContactoNombre('')
    setContactoTelefono('')
    setDireccion('')
    setNotas('')
    setPago('')
    setModalidad('mostrador')
    setSeleccion({})
    setBusqueda('')
    setError('')
    setRevision(prev => prev + 1)
  }

  async function registrar(event) {
    event.preventDefault()
    if (!pedidoHabilitado) {
      setError(mensajeHorario)
      return
    }
    if (envioEnCurso.current || !sede || !lineas.length) return
    if (modalidad === 'domicilio' && !direccion.trim()) {
      setError('Escribe la dirección de entrega.')
      return
    }
    if (esClienteFinal && (!contactoNombre.trim() || !contactoTelefono.trim())) {
      setError('Escribe el nombre y teléfono de CLIENTE-FINAL.')
      return
    }
    envioEnCurso.current = true
    setEnviando(true)
    setError('')
    try {
      const pedido = await api('/management/orders/', {
        method: 'POST',
        body: JSON.stringify({
          ...(esClienteFinal
            ? {
                cliente_final: true,
                contacto_nombre: contactoNombre.trim(),
                contacto_telefono: contactoTelefono.trim(),
              }
            : { cliente: Number(cliente) }),
          sede: sede.id_sede,
          modalidad,
          metodo_pago: pago,
          ...(modalidad === 'domicilio' && { direccion_entrega: direccion.trim() }),
          ...(modalidad === 'domicilio' && latitud !== '' && longitud !== '' && {
            latitud_entrega: Number(latitud).toFixed(6), longitud_entrega: Number(longitud).toFixed(6),
          }),
          ...(notas.trim() && { notas_cliente: notas.trim() }),
          items: lineas.map(p => ({ producto_id: p.id_producto, cantidad: seleccion[p.id_producto] })),
        }),
      })
      setRecibo(pedido)
    } catch (err) {
      setError(err.message)
      if (err.fields?.requiere_ubicacion) setRequiereUbicacion(true)
    } finally {
      envioEnCurso.current = false
      setEnviando(false)
    }
  }

  return (
    <main className="operator-order">
      <button type="button" className="operator-back" disabled={enviando} onClick={onBack}>
        <span aria-hidden="true">←</span> Volver al panel
      </button>
      <header className="operator-heading">
        <h1 ref={titulo} tabIndex={-1}>{recibo ? `Pedido #${recibo.id_pedido} registrado` : 'Crear pedido'}</h1>
        {sede && <p>{sede.nombre_sede} · {user.username}</p>}
      </header>
      {!user.sede ? <p className="account-error" role="alert">Solicita la asignación de una sede para registrar pedidos.</p>
        : cargando ? <p role="status">Cargando clientes y menú…</p>
        : errorCarga ? (
          <div className="operator-card">
            <p className="account-error" role="alert">{errorCarga}</p>
            <button type="button" className="secondary-button" onClick={() => setRevision(v => v + 1)}>Reintentar</button>
          </div>
        ) : recibo ? (
          <section className="operator-card operator-receipt" aria-label="Comprobante del pedido">
            <h2>Detalles del pedido</h2>
            <dl>
              <div><dt>Cliente</dt><dd>{recibo.cliente_final ? 'CLIENTE-FINAL · ' : ''}{recibo.cliente_nombre || `${clienteActual?.nombres || ''} ${clienteActual?.apellidos || ''}`}</dd></div>
              {(recibo.telefono_cliente || (esClienteFinal && contactoTelefono)) && <div><dt>Teléfono</dt><dd>{recibo.telefono_cliente || contactoTelefono}</dd></div>}
              <div><dt>Entrega</dt><dd>{recibo.modalidad === 'mostrador' ? 'Recogida en mostrador' : recibo.direccion_entrega}</dd></div>
              <div><dt>Método de pago</dt><dd>{pagos[recibo.metodo_pago]}</dd></div>
              <div><dt>Estado</dt><dd>{recibo.estado_pedido === 'Pendiente' ? 'Recibido' : recibo.estado_pedido}</dd></div>
            </dl>
            <button type="button" className="primary-button" onClick={nuevoPedido}>Crear otro pedido</button>
          </section>
        ) : (
          <form className="operator-form" onSubmit={registrar}>
            <div className="operator-fields">
              <section className="operator-card">
                <h2>Datos del pedido</h2>
                <p className={errorHorario || (horario && !horario.esta_abierta) ? 'service-hours-closed' : 'service-hours-status'}
                  role={errorHorario ? 'alert' : 'status'}>
                  {mensajeHorario}
                </p>
                <div className="operator-inputs">
                  <label className="operator-wide">Cliente
                    <select value={cliente} required disabled={enviando} onChange={e => elegirCliente(e.target.value)}>
                      <option value="">Selecciona un cliente</option>
                      {clientes.map(c => <option key={c.id} value={c.id}>{c.nombres} {c.apellidos} · {c.telefono || c.correo}</option>)}
                      <option value={CLIENTE_FINAL_ID}>CLIENTE-FINAL (sin cuenta)</option>
                    </select>
                  </label>
                  {!clientes.length && <p role="status" className="operator-wide">No hay clientes registrados; puedes usar CLIENTE-FINAL.</p>}
                  {esClienteFinal && <>
                    <label>Nombre del cliente
                      <input required maxLength={100} value={contactoNombre} disabled={enviando} onChange={e => setContactoNombre(e.target.value)} />
                    </label>
                    <label>Teléfono de contacto
                      <input required type="tel" maxLength={20} value={contactoTelefono} disabled={enviando} onChange={e => setContactoTelefono(e.target.value)} />
                    </label>
                  </>}
                  <label>Tipo de entrega
                    <select value={modalidad} disabled={enviando} onChange={e => setModalidad(e.target.value)}>
                      <option value="mostrador">Recogida en mostrador</option>
                      <option value="domicilio">A domicilio</option>
                    </select>
                  </label>
                  <label>Método de pago
                    <select value={pago} required disabled={enviando} onChange={e => setPago(e.target.value)}>
                      <option value="">Selecciona un método</option>
                      {Object.entries(pagos).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
                    </select>
                  </label>
                  {modalidad === 'domicilio' && <label className="operator-wide">Dirección de entrega
                    <input required maxLength={150} value={direccion} disabled={enviando} onChange={e => { setDireccion(e.target.value); setLatitud(''); setLongitud('') }} />
                  </label>}
                  {modalidad === 'domicilio' && requiereUbicacion && <>
                    <p className="operator-wide">Solicita al cliente las coordenadas de su dirección para comprobar la cobertura.</p>
                    <label>Latitud de entrega<input type="number" step="any" min="-90" max="90" required value={latitud} disabled={enviando} onChange={e => setLatitud(e.target.value)} /></label>
                    <label>Longitud de entrega<input type="number" step="any" min="-180" max="180" required value={longitud} disabled={enviando} onChange={e => setLongitud(e.target.value)} /></label>
                  </>}
                  <label className="operator-wide">Notas para cocina o entrega
                    <textarea maxLength={500} value={notas} disabled={enviando} onChange={e => setNotas(e.target.value)} />
                  </label>
                </div>
              </section>
              <section className="operator-card">
                <h2>Productos de la sede</h2>
                <input type="search" aria-label="Buscar producto" placeholder="Buscar por nombre" value={busqueda}
                  onChange={e => setBusqueda(e.target.value)} />
                {!visibles.length && <p>{busqueda ? 'Ningún producto coincide con la búsqueda.' : 'Esta sede aún no tiene productos publicados.'}</p>}
                <ul className="operator-products">
                  {visibles.map(p => (
                    <li key={p.id_producto}>
                      <div className="operator-product-photo"><ImagenProducto src={p.imagen_url} name={p.nombre_producto} /></div>
                      <div className="operator-product-info"><strong>{p.nombre_producto}</strong><small>{money(p.precio_venta)}</small></div>
                      <button type="button" className="secondary-button" disabled={enviando || !pedidoHabilitado || seleccion[p.id_producto] >= 20}
                        aria-label={`Agregar ${p.nombre_producto}`}
                        onClick={() => cambiarCantidad(p.id_producto, (seleccion[p.id_producto] || 0) + 1)}>Agregar</button>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
            <section className="operator-card operator-summary">
              <h2>Resumen del pedido</h2>
              {!lineas.length && <p>Agrega productos del menú de esta sede.</p>}
              <ul className="operator-lines">
                {lineas.map(p => (
                  <li key={p.id_producto}>
                    <div><strong>{p.nombre_producto}</strong><span>{money(importeCentavos(p, seleccion[p.id_producto]) / 100)}</span></div>
                    <div>
                      <label>Cant.
                        <select value={seleccion[p.id_producto]} disabled={enviando || !pedidoHabilitado} aria-label={`Cantidad de ${p.nombre_producto}`}
                          onChange={e => cambiarCantidad(p.id_producto, Number(e.target.value))}>
                          {cantidades.map(n => <option key={n} value={n}>{n}</option>)}
                        </select>
                      </label>
                      <button type="button" className="operator-remove" disabled={enviando || !pedidoHabilitado} aria-label={`Quitar ${p.nombre_producto}`}
                        onClick={() => cambiarCantidad(p.id_producto, 0)}>Quitar</button>
                    </div>
                  </li>
                ))}
              </ul>
              <p className="operator-subtotal"><span>Subtotal de productos</span><strong>{money(subtotal)}</strong></p>
              {error && <p role="alert" className="account-error">{error}</p>}
              <button className="primary-button" type="submit" disabled={enviando || !pedidoHabilitado || !lineas.length || !cliente}>
                {enviando ? 'Registrando…' : 'Registrar pedido'}
              </button>
            </section>
          </form>
        )}
    </main>
  )
}
