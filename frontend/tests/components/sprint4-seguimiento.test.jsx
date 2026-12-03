import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor } from '@testing-library/react'
import { api, apiResponse } from '../../src/api.js'
import useSeguimientoPedido from '../../src/hooks/useSeguimientoPedido.js'
import SeguimientoPedido from '../../src/components/SeguimientoPedido.jsx'
vi.mock('../../src/api.js', () => ({ api: vi.fn(), apiResponse: vi.fn() }))

const order = { id_pedido: 7, estado_pedido: 'Pendiente', modalidad: 'domicilio', detalles: [] }
const data = (state = 'Pendiente', eta = '2026-12-03T15:20:00Z') => ({ pedido: { ...order, estado_pedido: state },
  etapas: [{ estado: 'Pendiente', fecha: '2026-12-03T15:00:00Z' }, ...(state !== 'Pendiente' ? [{ estado: state, fecha: '2026-12-03T15:05:00Z' }] : [])],
  eta: ['Entregado', 'Cancelado'].includes(state) ? null : eta, origen_eta: 'calculada', hora_servidor: '2026-12-03T15:00:00Z',
  finalizado: ['Entregado', 'Cancelado'].includes(state), revision: state + eta })
function Screen({ id = 7 }) {
  const tracking = useSeguimientoPedido(id)
  return <><SeguimientoPedido tracking={tracking} />{tracking.error && !tracking.snapshot && <p role="alert">{tracking.error}</p>}</>
}
let channel
beforeEach(() => {
  vi.resetAllMocks()
  api.mockResolvedValue(data())
  apiResponse.mockImplementation((url, { signal }) => new Response(new ReadableStream({ start(controller) {
    channel = controller
    signal.addEventListener('abort', () => { try { controller.error(new DOMException('Abortado', 'AbortError')) } catch {} }, { once: true })
  } }), { headers: { 'Content-Type': 'text/event-stream' } }))
})
afterEach(() => vi.useRealTimers())
async function push(value) {
  await act(async () => channel.enqueue(new TextEncoder().encode(`event: snapshot\ndata: ${JSON.stringify(value)}\n\n`)))
}

it('D6 aplica el evento recibido a la línea de tiempo y recalcula el contador al cambiar ETA', async () => {
  render(<Screen />)
  await waitFor(() => expect(apiResponse).toHaveBeenCalled())
  expect(screen.getByText('Pedido recibido').closest('li')).toHaveAttribute('aria-current', 'step')
  await push(data('Preparando', '2026-12-03T15:30:00Z'))
  expect(screen.getByText('En preparación').closest('li')).toHaveAttribute('aria-current', 'step')
  expect(screen.getByRole('timer')).toHaveTextContent(/29 min|30 min/)
  await push(data('Entregado'))
  expect(screen.getByText('Entregado').closest('li')).toHaveAttribute('aria-current', 'step')
  expect(screen.queryByRole('timer')).not.toBeInTheDocument()
})

it('D6 muestra reconexión, conserva datos sin señal y recupera la conexión', async () => {
  render(<Screen />)
  await waitFor(() => expect(apiResponse).toHaveBeenCalledTimes(1))
  act(() => window.dispatchEvent(new Event('offline')))
  expect(screen.getByText(/Sin conexión/)).toBeVisible()
  expect(screen.getByText('Pedido recibido')).toBeVisible()
  act(() => window.dispatchEvent(new Event('online')))
  await waitFor(() => expect(apiResponse).toHaveBeenCalledTimes(2))
  expect(screen.getByText('Seguimiento en vivo')).toBeVisible()
})

it('D6 cae a consulta periódica cuando el canal en vivo falla repetidamente', async () => {
  vi.useFakeTimers()
  apiResponse.mockRejectedValue(new Error('Canal no disponible'))
  render(<Screen />)
  await act(async () => { await vi.advanceTimersByTimeAsync(7100) })
  expect(screen.getByText(/Actualización periódica activa/)).toBeVisible()
  expect(apiResponse).toHaveBeenCalledTimes(2)
  expect(api.mock.calls.length).toBeGreaterThanOrEqual(3)
})

it('D6 cancela solicitudes al salir y no conserva el pedido anterior al cambiar de ruta', async () => {
  const view = render(<Screen />)
  await waitFor(() => expect(apiResponse).toHaveBeenCalledTimes(1))
  const signal = apiResponse.mock.calls[0][1].signal
  api.mockRejectedValue(Object.assign(new Error('Pedido no encontrado'), { status: 404 }))
  view.rerender(<Screen id={8} />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Pedido no encontrado')
  expect(signal.aborted).toBe(true)
  expect(screen.queryByText('Pedido recibido')).not.toBeInTheDocument()
})

it('D6 representa cancelación sin progreso de entrega y permite recogida sin prometer domicilio', () => {
  const view = render(<SeguimientoPedido tracking={{ snapshot: data('Cancelado'), receivedAt: performance.now(), status: 'ended' }} />)
  expect(screen.getByText(/Pedido cancelado/)).toBeVisible()
  expect(screen.queryByRole('timer')).not.toBeInTheDocument()
  view.rerender(<SeguimientoPedido tracking={{ snapshot: { ...data('En Camino'), pedido: { ...order, estado_pedido: 'En Camino', modalidad: 'mostrador' } }, receivedAt: performance.now(), status: 'live' }} />)
  expect(screen.getByText('Tu pedido está listo para recoger.')).toBeVisible()
  expect(screen.queryByRole('timer')).not.toBeInTheDocument()
})
