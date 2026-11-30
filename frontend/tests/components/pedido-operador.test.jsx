import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import PedidoOperador from '../../src/pages/PedidoOperador.jsx'
import { api } from '../../src/api.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))

const operador = { username: 'ana.operador', role: 'operator', sede: 3 }
const cliente = { id: 7, nombres: 'Lucía', apellidos: 'Cruz', telefono: '3001234567', direccion_residencia: 'Calle 8' }
const producto = { id_producto: 18, nombre_producto: 'Limonada', precio_venta: '6500.00' }
const registrar = vi.fn()
let horarioAbierto = true

beforeEach(() => {
  vi.resetAllMocks()
  horarioAbierto = true
  api.mockImplementation(async (ruta, opciones) => {
    if (ruta === '/customers/') return [cliente]
    if (ruta === '/management/branches/') return [{ id_sede: 3, nombre_sede: 'Sede Centro' }]
    if (ruta === '/products/?sede=3') return [producto]
    if (ruta === '/branches/3/horario/') {
      return {
        horario_atencion_apertura: '16:00:00',
        horario_atencion_cierre: '01:00:00',
        esta_abierta: horarioAbierto,
      }
    }
    if (ruta === '/management/orders/') return registrar(JSON.parse(opciones.body))
    throw new Error(`Ruta inesperada ${ruta}`)
  })
  registrar.mockImplementation(async datos => ({ ...datos, id_pedido: 33, estado_pedido: 'Pendiente' }))
})

async function prepararPedido() {
  const persona = userEvent.setup()
  render(<PedidoOperador user={operador} onBack={vi.fn()} />)
  await persona.selectOptions(await screen.findByLabelText('Cliente'), '7')
  await persona.selectOptions(screen.getByLabelText('Método de pago'), 'efectivo')
  await persona.click(screen.getByRole('button', { name: 'Agregar Limonada' }))
  return persona
}

it('HU-C11 registra un pedido de mostrador en la sede del operador, sin dirección', async () => {
  const persona = await prepararPedido()
  expect(screen.queryByLabelText('Dirección de entrega')).not.toBeInTheDocument()
  await persona.selectOptions(screen.getByLabelText('Cantidad de Limonada'), '2')
  await persona.click(screen.getByRole('button', { name: 'Registrar pedido' }))
  expect(await screen.findByRole('heading', { name: 'Pedido #33 registrado' })).toHaveFocus()
  expect(registrar).toHaveBeenCalledExactlyOnceWith({
    cliente: 7, sede: 3, metodo_pago: 'efectivo', modalidad: 'mostrador',
    items: [{ producto_id: 18, cantidad: 2 }],
  })
  await persona.click(screen.getByRole('button', { name: 'Crear otro pedido' }))
  expect(await screen.findByLabelText('Cliente')).toHaveValue('')
  expect(screen.getByRole('button', { name: 'Registrar pedido' })).toBeDisabled()
})

it('registra CLIENTE-FINAL con contacto, domicilio y notas sin asignarle una cuenta', async () => {
  const persona = userEvent.setup()
  render(<PedidoOperador user={operador} onBack={vi.fn()} />)
  await persona.selectOptions(await screen.findByLabelText('Cliente'), 'cliente-final')
  await persona.type(screen.getByLabelText('Nombre del cliente'), 'Carlos Pérez')
  await persona.type(screen.getByLabelText('Teléfono de contacto'), '3001234567')
  await persona.selectOptions(screen.getByLabelText('Tipo de entrega'), 'domicilio')
  await persona.type(screen.getByLabelText('Dirección de entrega'), 'Carrera 12')
  await persona.selectOptions(screen.getByLabelText('Método de pago'), 'efectivo')
  await persona.type(screen.getByLabelText('Notas para cocina o entrega'), 'Sin cebolla')
  await persona.click(screen.getByRole('button', { name: 'Agregar Limonada' }))
  await persona.click(screen.getByRole('button', { name: 'Registrar pedido' }))

  expect(registrar).toHaveBeenCalledWith(expect.objectContaining({
    cliente_final: true,
    contacto_nombre: 'Carlos Pérez',
    contacto_telefono: '3001234567',
    modalidad: 'domicilio',
    direccion_entrega: 'Carrera 12',
    notas_cliente: 'Sin cebolla',
    items: [{ producto_id: 18, cantidad: 1 }],
  }))
  expect(registrar.mock.calls[0][0]).not.toHaveProperty('cliente')
})

it('HU-C11 permite editar la dirección de domicilio y conserva el formulario si falla el registro', async () => {
  registrar.mockRejectedValueOnce(new Error('El producto ya no está disponible.'))
  const persona = await prepararPedido()
  await persona.selectOptions(screen.getByLabelText('Tipo de entrega'), 'domicilio')
  const campo = screen.getByLabelText('Dirección de entrega')
  expect(campo).toHaveValue('Calle 8')
  await persona.clear(campo)
  await persona.click(screen.getByRole('button', { name: 'Registrar pedido' }))
  expect(registrar).not.toHaveBeenCalled()
  await persona.type(campo, 'Carrera 12')
  await persona.click(screen.getByRole('button', { name: 'Registrar pedido' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('El producto ya no está disponible.')
  expect(campo).toHaveValue('Carrera 12')
  expect(registrar.mock.calls[0][0]).toMatchObject({ modalidad: 'domicilio', direccion_entrega: 'Carrera 12' })
  await persona.click(screen.getByRole('button', { name: 'Quitar Limonada' }))
  expect(screen.getByRole('button', { name: 'Registrar pedido' })).toBeDisabled()
})

it('HU-C11 requiere una sede asignada antes de consultar datos de clientes', () => {
  render(<PedidoOperador user={{ ...operador, sede: null }} onBack={vi.fn()} />)
  expect(screen.getByRole('alert')).toHaveTextContent('asignación de una sede')
  expect(api).not.toHaveBeenCalled()
})

it('bloquea la creación de pedidos del operador cuando la sede está cerrada', async () => {
  horarioAbierto = false
  render(<PedidoOperador user={operador} onBack={vi.fn()} />)
  expect(await screen.findByText(/La sede está fuera de horario/)).toBeVisible()
  expect(screen.getByRole('button', { name: 'Agregar Limonada' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Registrar pedido' })).toBeDisabled()
  expect(registrar).not.toHaveBeenCalled()
})
