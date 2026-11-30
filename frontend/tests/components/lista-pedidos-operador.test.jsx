import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import PanelOperador from '../../src/pages/PanelOperador.jsx'
import { api } from '../../src/api.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))

const pedido = {
  id_pedido: 42,
  cliente: 3,
  cliente_nombre: 'Lucía Cruz',
  telefono_cliente: '3001234567',
  cliente_final: false,
  estado_pedido: 'Entregado',
  fecha_hora_pedido: '2026-11-30T10:00:00Z',
  modalidad: 'domicilio',
  direccion_entrega: 'Calle 8',
  metodo_pago: 'efectivo',
  detalles: [{ id_linea: 1, cantidad: 2, nombre_producto: 'Limonada' }],
}

beforeEach(() => {
  vi.resetAllMocks()
  api.mockImplementation(async ruta => {
    if (ruta === '/management/categories/') return []
    if (ruta === '/management/orders/?todos=true') return [pedido]
    throw new Error(`Ruta inesperada ${ruta}`)
  })
})

it('muestra la lista completa de pedidos del operador al abrir su pestaña', async () => {
  const persona = userEvent.setup()
  render(<PanelOperador />)
  await persona.click(screen.getByRole('button', { name: 'Lista de pedidos' }))

  expect(await screen.findByText('DX-0042')).toBeInTheDocument()
  expect(screen.getByText('Entregado')).toBeInTheDocument()
  expect(screen.getByText(/Lucía Cruz/)).toBeInTheDocument()
  expect(screen.getByText('2 × Limonada')).toBeInTheDocument()
  expect(api).toHaveBeenCalledWith('/management/orders/?todos=true')
})
