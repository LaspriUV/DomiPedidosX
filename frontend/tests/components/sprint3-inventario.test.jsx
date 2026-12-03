import { beforeEach, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../../src/api.js'
import GestionInventario from '../../src/pages/GestionInventario.jsx'
import PanelOperador from '../../src/pages/PanelOperador.jsx'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))
let inventory, alerts
const branches = [{ id_sede: 1, nombre_sede: 'Centro' }]
const products = [{ id_producto: 2, nombre_producto: 'Pizza', codigo_de_barras: 'pizza', activo: true }]
const low = { id_inventario: 3, nombre_producto: 'Pizza', nombre_sede: 'Centro', cantidad_disponible: 3, stock_minimo: 5, nivel: 'stock_bajo' }

beforeEach(() => {
  vi.resetAllMocks()
  inventory = { id_inventario: 3, producto: 2, producto_nombre: 'Pizza', codigo_de_barras: 'pizza',
    sede: 1, sede_nombre: 'Centro', cantidad_disponible: 3, stock_minimo: 5, stock_maximo: 100, activo: true, stock_bajo: true,
    actualizado_en: '2026-12-02T12:00:00Z' }
  alerts = [low]
  api.mockImplementation(async (path, options = {}) => {
    if (path === '/management/branches/') return branches
    if (path.startsWith('/management/products/')) return products
    if (path === '/management/inventory/alerts/') return alerts
    if (path === '/management/categories/') return []
    if (path === '/management/inventory/3/' && options.method === 'PATCH') {
      const data = JSON.parse(options.body)
      inventory = { ...inventory, ...data, stock_bajo: data.cantidad_disponible <= data.stock_minimo }
      return inventory
    }
    if (path === '/management/inventory/') return [{ ...inventory }]
    throw new Error(`Ruta inesperada: ${path}`)
  })
})

it('B12 edita cantidad y umbrales, muestra aviso y conserva los cambios al volver a cargar', async () => {
  const user = userEvent.setup()
  const view = render(<GestionInventario user={{ role: 'operator' }} />)
  await user.click(await screen.findByRole('button', { name: 'Editar', exact: true }))
  const modal = within(screen.getByRole('dialog'))
  expect(modal.getByLabelText('PRODUCTO')).toBeDisabled()
  expect(modal.getByRole('status')).toHaveTextContent('Stock bajo. Pizza en Centro')
  await user.clear(modal.getByLabelText('CANTIDAD DISPONIBLE'))
  await user.type(modal.getByLabelText('CANTIDAD DISPONIBLE'), '30')
  expect(modal.queryByRole('status')).not.toBeInTheDocument()
  await user.click(modal.getByRole('button', { name: 'Guardar cambios' }))
  expect(await screen.findByRole('status')).toHaveTextContent('actualizado correctamente')
  const call = api.mock.calls.find(([, options]) => options?.method === 'PATCH')
  expect(JSON.parse(call[1].body)).toMatchObject({ cantidad_disponible: 30, stock_minimo: 5, stock_maximo: 100, version: '2026-12-02T12:00:00Z' })
  view.unmount()
  render(<GestionInventario user={{ role: 'operator' }} />)
  expect(await screen.findByText('30')).toBeVisible()
})

it('B12 muestra errores de servidor sin cerrar ni perder el formulario', async () => {
  const user = userEvent.setup()
  render(<GestionInventario user={{ role: 'operator' }} />)
  await user.click(await screen.findByRole('button', { name: 'Editar', exact: true }))
  await screen.findByRole('option', { name: 'Pizza' })
  const original = api.getMockImplementation()
  api.mockImplementation((path, options) => options?.method === 'PATCH'
    ? Promise.reject(Object.assign(new Error('El inventario cambió mientras lo editabas.'), { status: 409 })) : original(path, options))
  await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('El inventario cambió')
  expect(screen.getByRole('dialog')).toBeVisible()
  expect(screen.getByLabelText('CANTIDAD DISPONIBLE')).toHaveValue(3)
})

it('B12 valida rangos antes de enviar y cancelar no cambia cantidades', async () => {
  const user = userEvent.setup()
  render(<GestionInventario user={{ role: 'operator' }} />)
  await user.click(await screen.findByRole('button', { name: 'Editar', exact: true }))
  await user.clear(screen.getByLabelText('STOCK MÍNIMO'))
  await user.type(screen.getByLabelText('STOCK MÍNIMO'), '101')
  await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('El stock mínimo no puede ser mayor')
  await user.click(screen.getByRole('button', { name: 'Cancelar', exact: true }))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(api.mock.calls.some(([, options]) => options?.method === 'PATCH')).toBe(false)
})

it('B15 informa en el panel, identifica sede y producto y retira la alerta al reabastecer', async () => {
  const user = userEvent.setup()
  const openInventory = vi.fn()
  render(<PanelOperador user={{ role: 'operator' }} onOpenInventory={openInventory} />)
  await user.click(await screen.findByRole('button', { name: 'Ver alertas de stock' }))
  expect(screen.getByRole('heading', { name: 'Pizza' })).toBeVisible()
  expect(screen.getByText('Centro')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Reabastecer inventario' }))
  expect(openInventory).toHaveBeenCalled()
  alerts = []
  act(() => window.dispatchEvent(new Event('domi:inventory-updated')))
  expect(await screen.findByText('No hay productos en el mínimo de stock.')).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Pizza' })).not.toBeInTheDocument()
})

it('B15 no comunica inventario normal si falló la consulta', async () => {
  const original = api.getMockImplementation()
  api.mockImplementation((path, options) => path === '/management/inventory/alerts/'
    ? Promise.reject(new Error('Sin conexión')) : original(path, options))
  const user = userEvent.setup()
  render(<PanelOperador user={{ role: 'operator' }} />)
  await user.click(await screen.findByRole('button', { name: 'Revisar alertas' }))
  expect(screen.getByRole('alert')).toHaveTextContent('Sin conexión')
  expect(screen.queryByText('No hay productos en el mínimo de stock.')).not.toBeInTheDocument()
})
