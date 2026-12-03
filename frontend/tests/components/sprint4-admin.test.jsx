import { beforeEach, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../../src/api.js'
import PanelAdministrativo from '../../src/pages/PanelAdministrativo.jsx'
import BusquedaPedidos from '../../src/components/admin/BusquedaPedidos.jsx'
import BusquedaClientes from '../../src/components/admin/BusquedaClientes.jsx'
import useConsulta from '../../src/hooks/useConsulta.js'
vi.mock('../../src/api.js', () => ({ api: vi.fn() }))
const options = { hoy: '2026-12-03', sedes: [{ id_sede: 1, nombre_sede: 'Centro' }, { id_sede: 2, nombre_sede: 'Norte' }], estados: ['Pendiente', 'Preparando', 'Entregado'], repartidores: [{ id: 1, nombre: 'Laura', sede: 1 }], zonas: [{ id: 1, sede_id: 1, nombre: 'Zona Centro', activa: true }, { id: 2, sede_id: 2, nombre: 'Zona Norte', activa: true }] }
const order = { id_pedido: 7, fecha: '2026-12-03T15:00:00Z', cliente_nombre: 'Ana Pérez', sede_nombre: 'Centro', estado: 'Preparando', repartidor_nombre: 'Laura', zonas: ['Zona Centro'], total: '20000' }
const page = (rows, count = rows.length, num = 1) => ({ count, pagina: num, paginas: Math.max(1, Math.ceil(count / 25)), results: rows })
beforeEach(() => vi.resetAllMocks())

it('F1/F2 muestra cuatro indicadores, sin datos para promedio ausente y ocupación por sede', async () => {
  api.mockImplementation(async path => {
    if (path.includes('/options/')) return options
    if (path.includes('/dashboard/')) return { pedidos: 8, ventas: '45000', tiempo_promedio_minutos: null, cancelaciones: 2, entregados_con_tiempo: 0, entregados_sin_tiempo: 1, actualizado_en: '2026-12-03T15:00:00Z' }
    return { en_cocina: 2, pendientes: 1, preparando: 1, capacidad: path.endsWith('sede=2') ? null : 4, porcentaje: path.endsWith('sede=2') ? null : 50, saturada: false }
  })
  render(<PanelAdministrativo user={{ role: 'admin', username: 'Admin' }} navigate={vi.fn()} onLogout={vi.fn()} />)
  expect(await screen.findByText('Pedidos del día')).toBeVisible()
  expect(screen.getByText('Pedidos del día').nextElementSibling).toHaveTextContent('8')
  expect(screen.getByText('Tiempo promedio').nextElementSibling).toHaveTextContent('Sin datos')
  expect(await screen.findByRole('meter')).toHaveAttribute('value', '50')
  await userEvent.selectOptions(screen.getByLabelText('Sede de cocina'), '2')
  expect(await screen.findByText('Capacidad sin configurar')).toBeVisible()
  expect(screen.queryByRole('meter')).not.toBeInTheDocument()
})

it('F3 aplica filtros simultáneos, muestra resultados y permite limpiar', async () => {
  api.mockImplementation(async path => page(path.includes('estado=Entregado') ? [] : [order]))
  const user = userEvent.setup()
  render(<BusquedaPedidos options={options} />)
  await screen.findByText('#7')
  await user.selectOptions(screen.getByLabelText('Sede', { exact: true }), '1')
  await user.selectOptions(screen.getByLabelText('Estado'), 'Entregado')
  await user.selectOptions(screen.getByLabelText('Zona de entrega'), '1')
  await user.selectOptions(screen.getByLabelText('Repartidor'), '1')
  await user.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
  expect(await screen.findByText(/No hay pedidos que coincidan/)).toBeVisible()
  const url = api.mock.calls.at(-1)[0]
  for (const param of ['sede=1', 'estado=Entregado', 'zona=1', 'repartidor=1', 'pagina=1']) expect(url).toContain(param)
  await user.click(screen.getByRole('button', { name: 'Limpiar filtros' }))
  expect(await screen.findByText('#7')).toBeVisible()
  expect(screen.getByLabelText('Zona de entrega')).toHaveValue('')
})

it('F3 pagina resultados y abre/cierra el detalle accesible del pedido', async () => {
  api.mockImplementation(async path => path.includes('/orders/7/')
    ? { id_pedido: 7, detalles: [], historial: [], total: '20000', sede_nombre: 'Centro', cliente_nombre: 'Ana Pérez', fecha_hora_pedido: order.fecha }
    : page([order], 26, path.includes('pagina=2') ? 2 : 1))
  const user = userEvent.setup()
  render(<BusquedaPedidos options={options} />)
  await screen.findByText('#7')
  await user.click(screen.getByRole('button', { name: 'Siguiente' }))
  await screen.findByText('26 resultados · Página 2 de 2')
  await user.click(screen.getByRole('button', { name: 'Ver pedido 7' }))
  expect(await screen.findByRole('dialog')).toBeVisible()
  expect(await within(screen.getByRole('dialog')).findByText('Historial del pedido')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Cerrar detalle' }))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

it('F4 busca, muestra datos e historial y conserva la búsqueda al volver', async () => {
  const c = { id_cliente: 3, nombre: 'Ana Pérez', correo: 'ana@example.org', telefono: '3001234567', direccion: 'Calle 1' }
  api.mockImplementation(async path => path.includes('/3/orders/') ? page([order]) : path.endsWith('/3/') ? c : page([c]))
  const user = userEvent.setup()
  render(<BusquedaClientes />)
  await user.type(screen.getByLabelText('Nombre, teléfono o correo'), 'ana@example.org')
  await user.click(screen.getByRole('button', { name: 'Buscar clientes' }))
  await waitFor(() => expect(api.mock.calls.at(-1)[0]).toContain('q=ana%40example.org'))
  await user.click(await screen.findByRole('button', { name: 'Ver historial de Ana Pérez' }))
  expect(await screen.findByText('Calle 1')).toBeVisible()
  expect(await screen.findByRole('table', { name: 'Historial de pedidos del cliente' })).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Volver a resultados de clientes' }))
  expect(screen.getByLabelText('Nombre, teléfono o correo')).toHaveValue('ana@example.org')
})

it('F4 un fallo de red no se presenta como ausencia de clientes y se puede reintentar', async () => {
  api.mockRejectedValueOnce(new Error('No hay conexión')).mockResolvedValue(page([]))
  render(<BusquedaClientes />)
  expect(await screen.findByRole('alert')).toHaveTextContent('No hay conexión')
  expect(screen.queryByText(/No hay clientes que coincidan/)).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Reintentar consulta' }))
  expect(await screen.findByText(/No hay clientes que coincidan/)).toBeVisible()
})

it('F1–F4 descartan respuestas tardías del filtro anterior', async () => {
  let first
  api.mockImplementation(path => path === '/primera' ? new Promise(resolve => { first = resolve }) : Promise.resolve({ name: 'Segunda' }))
  function Probe({ url }) { const { data } = useConsulta(url); return <p>{data?.name}</p> }
  const view = render(<Probe url="/primera" />)
  view.rerender(<Probe url="/segunda" />)
  await screen.findByText('Segunda')
  await act(async () => first({ name: 'Primera' }))
  expect(screen.queryByText('Primera')).not.toBeInTheDocument()
  expect(screen.getByText('Segunda')).toBeVisible()
})
