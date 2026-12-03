import { beforeEach, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from '../../src/App.jsx'
import { api } from '../../src/api.js'
import { money } from '../../src/utils/productos.js'

beforeEach(() => {
  localStorage.clear(); sessionStorage.clear()
  window.history.replaceState({}, '', '/login')
  window.scrollTo = vi.fn()
})

async function login(username) {
  const user = userEvent.setup()
  render(<App />)
  await user.type(screen.getByLabelText('Correo electrónico o usuario'), username)
  await user.type(screen.getByLabelText('Contraseña', { exact: true }), 'ClavePrueba-489!')
  await user.click(screen.getByRole('button', { name: 'Iniciar sesión', exact: true }))
  return user
}

it('F1/F2 administración real muestra métricas y ocupación de la sede elegida', async () => {
  const user = await login('s4.admin')
  await screen.findByRole('heading', { name: 'Panel administrativo' })
  const select = await screen.findByLabelText('Sede de los indicadores')
  const branch = within(select).getByRole('option', { name: 'Demo S4 Centro' }).value
  await user.selectOptions(select, branch)
  const expected = await api(`/management/dashboard/?sede=${branch}`)
  await waitFor(() => expect(screen.getByText('Pedidos del día').nextElementSibling).toHaveTextContent(String(expected.pedidos)))
  expect(screen.getByText('Ventas totales').nextElementSibling.textContent).toBe(money(expected.ventas))
  await user.selectOptions(screen.getByLabelText('Sede de cocina'), branch)
  await waitFor(() => expect(screen.getByRole('meter')).toHaveAttribute('value', '50'))
  expect(screen.getByText('2 pedidos en cocina')).toBeVisible()
})

it('F3/F4 consultas reales combinan filtros y enlazan cliente con su historial y detalle', async () => {
  const user = await login('s4.admin')
  await screen.findByRole('heading', { name: 'Panel administrativo' })
  await user.click(screen.getByRole('button', { name: 'Pedidos', exact: true }))
  const branchPicker = await screen.findByLabelText('Sede', { exact: true })
  const branch = within(branchPicker).getByRole('option', { name: 'Demo S4 Centro' }).value
  await user.selectOptions(branchPicker, branch)
  await user.selectOptions(screen.getByLabelText('Estado'), 'Entregado')
  await user.selectOptions(screen.getByLabelText('Zona de entrega'), within(screen.getByLabelText('Zona de entrega')).getByRole('option', { name: 'Zona S4 Centro' }).value)
  await user.selectOptions(screen.getByLabelText('Repartidor'), within(screen.getByLabelText('Repartidor')).getByRole('option', { name: 'Camilo Demo S4' }).value)
  await user.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
  expect(await screen.findByText('1 resultado · Página 1 de 1')).toBeVisible()
  await user.click(screen.getByRole('button', { name: /^Ver pedido / }))
  const dialog = await screen.findByRole('dialog')
  expect(await within(dialog).findByText('Historial del pedido')).toBeVisible()
  expect(within(dialog).getByText(/1 × Pizza S4 Centro/)).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Cerrar detalle' }))
  await user.click(screen.getByRole('button', { name: 'Clientes', exact: true }))
  await user.type(screen.getByLabelText('Nombre, teléfono o correo'), 's4.cliente@example.org')
  await user.click(screen.getByRole('button', { name: 'Buscar clientes' }))
  await user.click(await screen.findByRole('button', { name: 'Ver historial de Ana Demo S4' }))
  expect(await screen.findByText('Centro de Cali, demo S4')).toBeVisible()
  const history = await screen.findByRole('table', { name: 'Historial de pedidos del cliente' })
  expect(within(history).getAllByRole('row')).toHaveLength(6)
})

it('D6 recibe cambios reales de cocina por SSE, mantiene ETA y recupera después de perder señal', async () => {
  const user = await login('s4.cliente@example.org')
  await user.click(await screen.findByRole('button', { name: /Mis pedidos/ }))
  const orders = await api('/orders/')
  const pending = orders.find(p => p.notas_cliente === 'DEMO-S4: escenario 1')
  await user.click(await screen.findByRole('button', { name: `Ver detalle del pedido ${pending.id_pedido}` }))
  expect(await screen.findByText('Seguimiento en vivo')).toBeVisible()
  expect(screen.getByRole('timer')).toBeVisible()
  const tokens = await api('/auth/login/', { auth: false, method: 'POST', body: JSON.stringify({ username: 's4.cocina', password: 'ClavePrueba-489!' }) })
  const advance = state => api(`/pedidos/${pending.id_pedido}/estado/`, { auth: false, method: 'PATCH', headers: { Authorization: `Bearer ${tokens.access}` }, body: JSON.stringify({ estado: state }) })
  await advance('Preparando')
  await waitFor(() => expect(screen.getByText('En preparación').closest('li')).toHaveAttribute('aria-current', 'step'), { timeout: 4000 })
  act(() => window.dispatchEvent(new Event('offline')))
  expect(await screen.findByText(/Sin conexión/)).toBeVisible()
  await advance('En Camino')
  act(() => window.dispatchEvent(new Event('online')))
  await waitFor(() => expect(screen.getByText('En camino').closest('li')).toHaveAttribute('aria-current', 'step'), { timeout: 4000 })
  expect(screen.getByRole('timer')).toBeVisible()
  await user.click(screen.getByRole('button', { name: /Mis pedidos/ }))
  const delivered = orders.find(p => p.estado_pedido === 'Entregado')
  await user.click(await screen.findByRole('button', { name: `Ver detalle del pedido ${delivered.id_pedido}` }))
  expect(await screen.findByText('Pedido finalizado')).toBeVisible()
  expect(screen.queryByRole('timer')).not.toBeInTheDocument()
})
