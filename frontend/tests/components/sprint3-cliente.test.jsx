import { beforeEach, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import MenuPromociones from '../../src/pages/MenuPromociones.jsx'
import { api } from '../../src/api.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))
const customer = { id: 9, role: 'customer', nombres: 'Eva', direccion_residencia: 'Calle 1' }
const products = [{ id: 1, name: 'Pizza', price: '10000' }]
const allowed = { disponible: true, codigo: 'DISPONIBLE', detail: 'La sede puede recibir tu pedido.', alternativas: [], requiere_ubicacion: true }
const outside = { ...allowed, disponible: false, codigo: 'FUERA_DE_COBERTURA', detail: 'Tu dirección está fuera de la zona de cobertura.' }
const full = { ...allowed, disponible: false, codigo: 'CAPACIDAD_ALCANZADA', detail: 'Esta sede alcanzó su capacidad de pedidos.' }
const navigate = vi.fn(), alternative = vi.fn()
let availability, submit
const button = name => screen.getByRole('button', { name })

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  availability = allowed
  submit = { id_pedido: 17 }
  api.mockImplementation(async (path, options) => {
    if (path.endsWith('/horario/')) return { esta_abierta: true, horario_atencion_apertura: '00:00', horario_atencion_cierre: '23:59' }
    if (path === '/orders/availability/') return typeof availability === 'function' ? availability(options) : availability
    if (path === '/orders/') { if (submit instanceof Error) throw submit; return submit }
    throw new Error(`Ruta inesperada: ${path}`)
  })
})

async function openReview(userData = customer) {
  const user = userEvent.setup()
  render(<MenuPromociones products={products} categories={[]} user={userData} branch="1" branchName="Centro"
    catalogReady navigate={navigate} onAlternative={alternative} />)
  await waitFor(() => expect(button('Agregar Pizza')).toBeEnabled())
  await user.click(button('Agregar Pizza'))
  await user.click(button('Continuar pedido'))
  return user
}

it('E11 bloquea confirmación fuera de cobertura y conserva carrito y dirección', async () => {
  availability = outside
  const user = await openReview()
  expect(await screen.findByRole('alert')).toHaveTextContent('fuera de la zona de cobertura')
  expect(button('Confirmar pedido')).toBeDisabled()
  await user.click(button('Confirmar pedido'))
  expect(api.mock.calls.some(([path]) => path === '/orders/')).toBe(false)
  expect(screen.getByLabelText('Dirección de entrega')).toHaveValue('Calle 1')
  expect(localStorage.getItem('domi_carrito:9:1')).toContain('"cantidad":1')
})

it('E11 cambiar la dirección invalida coordenadas y exige una verificación nueva', async () => {
  const user = await openReview({ ...customer, latitud: '3.451600', longitud: '-76.532000' })
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
  availability = { ...outside, codigo: 'UBICACION_REQUERIDA', detail: 'Indica la ubicación de entrega.' }
  await user.type(screen.getByLabelText('Dirección de entrega'), ' apartamento 2')
  expect(button('Confirmar pedido')).toBeDisabled()
  expect(screen.getByLabelText('Latitud de entrega')).toHaveValue(null)
  expect(screen.getByLabelText('Longitud de entrega')).toHaveValue(null)
  await screen.findByText('Indica la ubicación de entrega.')
  availability = allowed
  await user.type(screen.getByLabelText('Latitud de entrega'), '3.4516')
  await user.type(screen.getByLabelText('Longitud de entrega'), '-76.532')
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
  await user.click(button('Confirmar pedido'))
  expect(navigate).toHaveBeenCalledWith('/mis-pedidos/17')
  const payload = JSON.parse(api.mock.calls.find(([path]) => path === '/orders/')[1].body)
  expect(payload.latitud_entrega).toBe('3.451600')
  expect(payload.direccion_entrega).toBe('Calle 1 apartamento 2')
})

it('E13 muestra una sede alternativa y permite abrir su menú sin enviar el pedido', async () => {
  availability = { ...full, alternativas: [{ sede: 2, nombre_sede: 'Norte' }] }
  const user = await openReview()
  await user.click(await screen.findByRole('button', { name: 'Ver menú de Norte' }))
  expect(alternative).toHaveBeenCalledWith(2)
  expect(button('Confirmar pedido')).toBeDisabled()
  expect(localStorage.getItem('domi_carrito:9:1')).toContain('"cantidad":1')
})

it('E13 sin alternativa informa y se habilita al liberarse capacidad', async () => {
  availability = full
  const user = await openReview()
  expect(await screen.findByText(/No hay otra sede disponible/)).toBeVisible()
  availability = allowed
  await user.click(button('Revisar disponibilidad'))
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
})

it('E13 usa el rechazo final del servidor si se ocupa el último cupo', async () => {
  const user = await openReview()
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
  submit = Object.assign(new Error(full.detail), { status: 409, fields: full })
  await user.click(button('Confirmar pedido'))
  expect(await screen.findByRole('alert')).toHaveTextContent(full.detail)
  expect(button('Confirmar pedido')).toBeDisabled()
  expect(navigate).not.toHaveBeenCalled()
  expect(localStorage.getItem('domi_carrito:9:1')).not.toBeNull()
})

it('un fallo de consulta impide confirmar y ofrece reintento', async () => {
  availability = () => { throw new Error('Sin conexión') }
  const user = await openReview()
  expect(await screen.findByRole('alert')).toHaveTextContent('Sin conexión')
  expect(button('Confirmar pedido')).toBeDisabled()
  availability = allowed
  await user.click(button('Revisar disponibilidad'))
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
})

it('ignora una respuesta vieja cuando la dirección cambia', async () => {
  let resolveOld
  availability = () => new Promise(resolve => { resolveOld = resolve })
  const user = await openReview()
  await waitFor(() => expect(resolveOld).toBeTypeOf('function'))
  availability = outside
  await user.type(screen.getByLabelText('Dirección de entrega'), ' nueva')
  expect(await screen.findByRole('alert')).toHaveTextContent(outside.detail)
  await act(async () => resolveOld(allowed))
  expect(button('Confirmar pedido')).toBeDisabled()
})

it('ubicación denegada deja introducir coordenadas manualmente', async () => {
  const getCurrentPosition = vi.fn((success, failure) => failure({ code: 1 }))
  Object.defineProperty(navigator, 'geolocation', { configurable: true, value: { getCurrentPosition } })
  availability = { ...outside, codigo: 'UBICACION_REQUERIDA', detail: 'Indica la ubicación.' }
  const user = await openReview()
  await user.click(await screen.findByRole('button', { name: 'Usar mi ubicación actual' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('No pudimos obtener tu ubicación')
  expect(screen.getByLabelText('Latitud de entrega')).toBeEnabled()
  expect(button('Confirmar pedido')).toBeDisabled()
})
