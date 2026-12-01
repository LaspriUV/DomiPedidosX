import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import PedidosActivosOperador from '../../src/components/PedidosActivosOperador.jsx'
import { api } from '../../src/api.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))

const pedido = {
  id_pedido: 8,
  cliente: 4,
  cliente_nombre: 'Lucía Cruz',
  estado_pedido: 'Pendiente',
  direccion_entrega: 'Calle 8',
  detalles: [{ id_linea: 1, cantidad: 1, nombre_producto: 'Limonada' }],
}

beforeEach(() => vi.resetAllMocks())
afterEach(() => vi.restoreAllMocks())

it('permite cancelar solo un pedido pendiente y refresca la lista', async () => {
  let activo = true
  api.mockImplementation(async (path, options) => {
    if (path === '/management/orders/') return activo ? [pedido] : []
    if (path === '/orders/8/cancel/' && options.method === 'POST') {
      activo = false
      return { message: 'Pedido cancelado.' }
    }
    throw new Error(`Ruta inesperada ${path}`)
  })
  vi.spyOn(window, 'confirm').mockReturnValue(true)

  const persona = userEvent.setup()
  render(<PedidosActivosOperador user={{ role: 'operator' }} />)
  await persona.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))

  expect(api).toHaveBeenCalledWith('/orders/8/cancel/', { method: 'POST' })
  expect(await screen.findByText('Pedido cancelado.')).toBeInTheDocument()
  expect(await screen.findByText('No hay pedidos activos en tu sede.')).toBeInTheDocument()
})

it('no presenta una acción de cancelación cuando cocina ya inició', async () => {
  api.mockResolvedValue([{ ...pedido, estado_pedido: 'Preparando' }])
  render(<PedidosActivosOperador user={{ role: 'operator' }} />)

  expect(await screen.findByText('Cocina ya inició el flujo; este pedido no se puede cancelar.')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Cancelar pedido' })).not.toBeInTheDocument()
})

it('permite al operador confirmar la recogida de un pedido de mostrador listo', async () => {
  const pedidoMostrador = {
    ...pedido,
    modalidad: 'mostrador',
    estado_pedido: 'En Camino',
    direccion_entrega: '',
  }
  api.mockImplementation(async (path, options) => {
    if (path === '/management/orders/') return [pedidoMostrador]
    if (path === '/pedidos/8/estado/' && options.method === 'PATCH') return { estado_actual: 'Entregado' }
    throw new Error(`Ruta inesperada ${path}`)
  })

  const persona = userEvent.setup()
  render(<PedidosActivosOperador user={{ role: 'operator' }} />)
  await persona.click(await screen.findByRole('button', { name: 'Confirmar recogida' }))

  expect(api).toHaveBeenCalledWith('/pedidos/8/estado/', {
    method: 'PATCH',
    body: JSON.stringify({ estado: 'Entregado' }),
  })
})
