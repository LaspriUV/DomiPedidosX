import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api, apiResponse } from '../../src/api.js'
import MenuPromociones from '../../src/pages/MenuPromociones.jsx'
import PedidosCliente from '../../src/pages/PedidosCliente.jsx'
import { money } from '../../src/utils/productos.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn(), apiResponse: vi.fn() }))

const cliente = { id: 28, role: 'customer', nombres: 'Eva', direccion_residencia: 'Calle 4' }
const productos = [
  { id: 1, name: 'Pizza', price: '9000.50', image: '/pizza.jpg' },
  { id: 2, name: 'Limonada', price: '5000' },
]
const horarioAbierto = {
  horario_atencion_apertura: '16:00:00',
  horario_atencion_cierre: '01:00:00',
  esta_abierta: true,
}
const navigate = vi.fn()
const menu = (user = cliente, branch = '3', overrides = {}) =>
  <MenuPromociones key={`${user.id}:${branch}`} user={user} branch={branch} branchName="Centro"
    categories={[]} products={productos} catalogReady navigate={navigate} {...overrides} />
const pedido = {
  id_pedido: 9, estado_pedido: 'Pendiente', fecha_hora_pedido: '2025-11-18T17:10:00Z',
  direccion_entrega: 'Calle 4',
  detalles: [{ id_linea: 1, nombre_producto: 'Pizza', cantidad: 2, precio_unitario_aplicado: '9000.50', subtotal_linea: null }],
}
const snapshot = p => ({ pedido: p, etapas: [{ estado: 'Pendiente', fecha: p.fecha_hora_pedido }], eta: null, hora_servidor: new Date().toISOString(), finalizado: ['Entregado', 'Cancelado'].includes(p.estado_pedido), revision: JSON.stringify(p) })
const verDetalle = () => render(<PedidosCliente orderId="9" navigate={navigate} />)
const boton = name => screen.getByRole('button', { name })
const resumen = () => within(screen.getByRole('complementary', { name: /^Mi pedido/ }))

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  apiResponse.mockImplementation((path, { signal }) => new Promise((resolve, reject) => { signal.addEventListener('abort', () => reject(new DOMException('Abortado', 'AbortError')), { once: true }) }))
  api.mockImplementation(async path => path.endsWith('/horario/') ? horarioAbierto
    : path === '/orders/availability/' ? { disponible: true, codigo: 'DISPONIBLE', detail: 'Disponible', alternativas: [] } : undefined)
})

it('C1/C3 suma unidades, conserva otros productos y aísla el carrito por cliente y sede', async () => {
  const user = userEvent.setup()
  const view = render(menu())
  await waitFor(() => expect(boton('Agregar Pizza')).toBeEnabled())
  await user.click(boton('Agregar Pizza'))
  await user.click(boton('Agregar Pizza'))
  await user.click(boton('Agregar Limonada'))
  expect(resumen().getByAltText('Pizza')).toBeVisible()
  expect(resumen().getByRole('heading')).toHaveTextContent('3 unidades')
  expect(resumen().getByText('Subtotal').nextElementSibling.textContent).toBe(money(23001))
  await user.type(resumen().getByLabelText('Indicaciones para Limonada'), 'Sin azúcar')
  await user.click(boton('Eliminar Pizza del carrito'))
  expect(resumen().queryByText('Pizza')).not.toBeInTheDocument()
  expect(resumen().getByText('Subtotal').nextElementSibling.textContent).toBe(money(5000))
  view.rerender(menu(cliente, '8'))
  expect(resumen().getByRole('heading')).toHaveTextContent('0 unidades')
  view.rerender(menu({ ...cliente, id: 77 }))
  expect(resumen().getByRole('heading')).toHaveTextContent('0 unidades')
  view.rerender(menu(cliente, '3', { products: [], catalogReady: false }))
  view.rerender(menu())
  expect(resumen().getByLabelText('Indicaciones para Limonada')).toHaveValue('Sin azúcar')
  expect(resumen().getByRole('heading')).toHaveTextContent('1 unidad')
})

it('C1 conserva el carrito al fallar el envío y abre el detalle tras confirmar', async () => {
  const user = userEvent.setup()
  render(menu())
  await waitFor(() => expect(boton('Agregar Pizza')).toBeEnabled())
  await user.click(boton('Agregar Pizza'))
  await user.type(resumen().getByLabelText('Indicaciones para Pizza'), 'Sin cebolla')
  await user.click(boton('Continuar pedido'))
  expect(api).not.toHaveBeenCalledWith('/orders/', expect.anything())
  await waitFor(() => expect(boton('Confirmar pedido')).toBeEnabled())
  api.mockRejectedValueOnce(new Error('Revisa la conexión')).mockResolvedValueOnce({ id_pedido: 9 })
  await user.selectOptions(screen.getByLabelText('Medio de pago simulado'), 'tarjeta')
  await user.click(boton('Confirmar pedido'))
  expect(await screen.findByRole('alert')).toHaveTextContent('Revisa la conexión')
  expect(resumen().getByRole('heading', { name: /^Mi pedido/ })).toHaveTextContent('1 unidad')
  await user.click(boton('Confirmar pedido'))
  expect(navigate).toHaveBeenCalledWith('/mis-pedidos/9')
  const orderCall = api.mock.calls.find(([path]) => path === '/orders/')
  expect(JSON.parse(orderCall[1].body)).toEqual({
    sede: 3, direccion_entrega: 'Calle 4', metodo_pago: 'tarjeta', notas_cliente: 'Pizza: Sin cebolla',
    items: [{ producto_id: 1, cantidad: 1 }],
  })
  expect(localStorage.getItem('domi_carrito:28:3')).toBeNull()
})

it('deshabilita la compra fuera del horario de la sede', async () => {
  const user = userEvent.setup()
  api.mockImplementation(async path => path.endsWith('/horario/')
    ? { ...horarioAbierto, esta_abierta: false }
    : undefined)
  render(menu())

  expect(await screen.findByText(/La sede está fuera de horario/)).toBeVisible()
  expect(boton('Agregar Pizza')).toBeDisabled()
  expect(resumen().getByRole('button', { name: 'Continuar pedido' })).toBeDisabled()
  await user.click(boton('Agregar Pizza'))
  expect(resumen().getByRole('heading')).toHaveTextContent('0 unidades')
  expect(api).not.toHaveBeenCalledWith('/orders/', expect.anything())
})

it('C5/C8 solo envía cancelación después de la segunda confirmación', async () => {
  const user = userEvent.setup()
  let estado = 'Pendiente'
  api.mockImplementation(async (path, options) => {
    if (options.method === 'POST') {
      estado = 'Cancelado'
      return { message: 'Pedido cancelado.' }
    }
    return snapshot({ ...pedido, estado_pedido: estado })
  })
  verDetalle()
  await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
  expect(screen.getByRole('dialog')).toBeVisible()
  await user.click(boton('Conservar pedido'))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(api.mock.calls.filter(([, options]) => options.method === 'POST')).toHaveLength(0)
  await user.click(boton('Cancelar pedido'))
  await user.click(boton('Sí, cancelar pedido'))
  expect(api).toHaveBeenCalledWith('/orders/9/cancel/', { method: 'POST' })
  expect(await screen.findByText('Cancelado', { exact: true })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Cancelar pedido' })).not.toBeInTheDocument()
})

it('C5 muestra el rechazo del servidor si cocina inicia la preparación durante el diálogo', async () => {
  const user = userEvent.setup()
  api.mockResolvedValueOnce(snapshot(pedido))
    .mockRejectedValueOnce(new Error('El pedido ya está en preparación.'))
    .mockResolvedValue(snapshot({ ...pedido, estado_pedido: 'Preparando' }))
  verDetalle()
  await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
  await user.click(boton('Sí, cancelar pedido'))
  expect(await screen.findByRole('alert')).toHaveTextContent('El pedido ya está en preparación.')
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Cancelar pedido' })).not.toBeInTheDocument())
  expect(screen.getByText('Preparando')).toBeVisible()
})

it('permite calificar al repartidor y muestra la observación guardada en el pedido', async () => {
  const user = userEvent.setup()
  api.mockImplementation(async (path, options) => {
    if (path === '/orders/9/tracking/') {
      return snapshot({
        ...pedido,
        estado_pedido: 'Entregado',
        modalidad: 'domicilio',
        puede_calificar_repartidor: true,
        calificacion_repartidor: null,
        observacion_repartidor: '',
      })
    }
    if (path === '/orders/9/calificar-repartidor/' && options.method === 'POST') {
      return {
        calificacion_repartidor: 5,
        observacion_repartidor: 'Llegó rápido y fue amable.',
      }
    }
    throw new Error(`Ruta inesperada ${path}`)
  })

  verDetalle()
  await user.click(await screen.findByRole('button', { name: '5 estrellas' }))
  await user.type(
    screen.getByLabelText('Descripción, reporte o reclamo (opcional)'),
    'Llegó rápido y fue amable.'
  )
  await user.click(screen.getByRole('button', { name: 'Enviar calificación' }))

  expect(api).toHaveBeenCalledWith('/orders/9/calificar-repartidor/', {
    method: 'POST',
    body: JSON.stringify({
      calificacion_repartidor: 5,
      observacion_repartidor: 'Llegó rápido y fue amable.',
    }),
  })
  expect(await screen.findByText('Gracias por compartir tu opinión sobre la entrega.')).toBeVisible()
  expect(screen.getByText('Llegó rápido y fue amable.')).toBeVisible()
  expect(screen.queryByRole('form', { name: 'Calificar servicio del repartidor' })).not.toBeInTheDocument()
})

it('solo muestra la opción de calificar cuando el pedido está entregado y tiene repartidor', async () => {
  api.mockResolvedValue(snapshot({ ...pedido, puede_calificar_repartidor: false }))
  verDetalle()

  await screen.findByText('Pedido #9')
  expect(screen.queryByRole('form', { name: 'Calificar servicio del repartidor' })).not.toBeInTheDocument()
})
