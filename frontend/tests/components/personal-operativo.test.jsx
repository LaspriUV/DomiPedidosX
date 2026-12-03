import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import TableroCocina from '../../src/pages/TableroCocina.jsx'
import PedidosRepartidor from '../../src/pages/PedidosRepartidor.jsx'
import { api } from '../../src/api.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))

const userCocina = { username: 'cocina', role: 'kitchen', sede: 1, sede_nombre: 'Centro' }
const userRepartidor = { username: 'repartidor', role: 'courier', sede: 1, sede_nombre: 'Centro' }

beforeEach(() => vi.resetAllMocks())
afterEach(() => vi.restoreAllMocks())

it('la cocina actualiza el estado desde el tablero Kanban', async () => {
  let estado = 'Pendiente'
  api.mockImplementation(async (path, options) => {
    if (path === '/pedidos/cocina/') {
      const pedido = {
        id_pedido: 21,
        sede_id: 1,
        sede_nombre: 'Centro',
        estado_pedido: estado,
        fecha_hora_pedido: new Date().toISOString(),
        notas_cliente: '',
        detalles: [{ id_linea: 1, cantidad: 2, nombre_producto: 'Pizza' }],
      }
      return {
        pedidos_por_estado: {
          recibidos: estado === 'Pendiente' ? [pedido] : [],
          en_preparacion: estado === 'Preparando' ? [pedido] : [],
          en_camino: estado === 'En Camino' ? [pedido] : [],
        },
      }
    }
    if (path === '/pedidos/21/estado/') {
      estado = JSON.parse(options.body).estado
      return { estado_actual: estado }
    }
    throw new Error(`Ruta inesperada ${path}`)
  })

  const persona = userEvent.setup()
  render(<TableroCocina user={userCocina} onLogout={vi.fn()} />)
  await persona.click(await screen.findByRole('button', { name: 'Iniciar preparación' }))

  expect(api).toHaveBeenCalledWith('/pedidos/21/estado/', {
    method: 'PATCH',
    body: JSON.stringify({ estado: 'Preparando' }),
  })
  expect(await screen.findByText('DX-0021 pasó a Preparando.')).toBeInTheDocument()
  expect(screen.getByText('2 × Pizza')).toBeInTheDocument()

  await persona.click(await screen.findByRole('button', { name: 'Marcar en camino' }))
  expect(api).toHaveBeenCalledWith('/pedidos/21/estado/', {
    method: 'PATCH',
    body: JSON.stringify({ estado: 'En Camino' }),
  })
  expect(await screen.findByText('DX-0021 pasó a En Camino.')).toBeInTheDocument()
})

it('el repartidor acepta un pedido En Camino y confirma la entrega antes de cerrarlo', async () => {
  let asignado = false
  let entregado = false
  api.mockImplementation(async (path, options) => {
    if (path === '/repartidor/pedidos/') {
      return entregado ? [] : [{
        id_pedido: 48,
        estado_pedido: 'En Camino',
        asignado_a_mi: asignado,
        sede_id: 1,
        sede_nombre: 'Centro',
        cliente_nombre: 'Valentina Rodríguez',
        telefono_cliente: '3001234567',
        direccion_entrega: 'Calle 85 # 15-20',
        notas_cliente: 'Llamar al llegar',
        metodo_pago: 'tarjeta',
        detalles: [{ id_linea: 1, cantidad: 1, nombre_producto: 'Margarita' }],
      }]
    }
    if (path === '/repartidor/pedidos/48/aceptar/' && options.method === 'POST') {
      asignado = true
      return { id_pedido: 48, estado_pedido: 'En Camino', asignado_a_mi: true }
    }
    if (path === '/pedidos/48/estado/') {
      entregado = JSON.parse(options.body).estado === 'Entregado'
      return { estado_actual: 'Entregado' }
    }
    throw new Error(`Ruta inesperada ${path}`)
  })

  const persona = userEvent.setup()
  render(<PedidosRepartidor user={userRepartidor} onLogout={vi.fn()} />)
  expect(screen.getByText('Repartidor · Centro')).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Detalle del pedido' })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Ruta y navegación' })).not.toBeInTheDocument()
  expect(screen.getByRole('region', { name: 'Entregas asignadas' })).toBeInTheDocument()
  await persona.click(await screen.findByRole('button', { name: 'Aceptar pedido' }))
  expect(api).toHaveBeenCalledWith('/repartidor/pedidos/48/aceptar/', { method: 'POST' })
  expect(await screen.findByRole('button', { name: 'Marcar entregado' })).toBeInTheDocument()

  await persona.click(screen.getByRole('button', { name: 'Marcar entregado' }))
  expect(screen.getByRole('dialog')).toHaveTextContent('¿Confirmas que DX-0048 fue recibido')
  await persona.click(screen.getByRole('button', { name: 'Confirmar entrega' }))

  await waitFor(() => expect(api).toHaveBeenCalledWith('/pedidos/48/estado/', {
    method: 'PATCH',
    body: JSON.stringify({ estado: 'Entregado' }),
  }))
  expect(await screen.findByText('DX-0048 quedó registrado como entregado.')).toBeInTheDocument()
  expect(await screen.findByText('Sin pedidos asignados')).toBeInTheDocument()
})
