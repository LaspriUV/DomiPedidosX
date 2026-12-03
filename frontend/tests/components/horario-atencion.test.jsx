import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import HorarioAtencion from '../../src/components/HorarioAtencion.jsx'
import { api } from '../../src/api.js'

vi.mock('../../src/api.js', () => ({ api: vi.fn() }))

const sedes = [
  { id_sede: 3, nombre_sede: 'Sede Centro' },
  { id_sede: 5, nombre_sede: 'Sede Norte' },
]
const horario = {
  id_sede: 3,
  nombre_sede: 'Sede Centro',
  activa: true,
  dias_atencion: [2, 3, 4, 5, 6],
  horario_atencion_apertura: '08:00:00',
  horario_atencion_cierre: '22:00:00',
  esta_abierta: true,
}

beforeEach(() => {
  vi.resetAllMocks()
  api.mockImplementation(async ruta => {
    if (ruta === '/management/branches/') return sedes
    if (ruta.endsWith('/horario/')) {
      return { ...horario, id_sede: Number(ruta.split('/')[2]), nombre_sede: ruta.includes('/5/') ? 'Sede Norte' : 'Sede Centro' }
    }
    throw new Error(`Ruta inesperada ${ruta}`)
  })
})

it('permite al operador configurar los días y horario semanal de su sede', async () => {
  const user = userEvent.setup()
  render(<HorarioAtencion user={{ role: 'operator', sede: 3 }} />)
  await waitFor(() => expect(screen.getByLabelText('Apertura')).toHaveValue('08:00'))

  await user.click(screen.getByRole('button', { name: /Cargar horario miércoles/ }))
  expect(screen.getByLabelText('Apertura')).toHaveValue('16:00')
  expect(screen.getByLabelText('Cierre')).toHaveValue('23:00')
  expect(screen.getByLabelText('Lunes')).not.toBeChecked()
  expect(screen.getByLabelText('Miércoles')).toBeChecked()

  api.mockImplementation(async (ruta, options) => {
    if (ruta === '/management/branches/') return sedes
    if (ruta === '/branches/3/horario/' && options?.method === 'PATCH') {
      return { ...horario, horario_atencion_apertura: '16:00:00', horario_atencion_cierre: '23:00:00' }
    }
    if (ruta === '/branches/3/horario/') return horario
    throw new Error(`Ruta inesperada ${ruta}`)
  })
  await user.click(screen.getByRole('button', { name: 'Guardar horario' }))

  await waitFor(() => expect(api).toHaveBeenCalledWith('/branches/3/horario/', {
    method: 'PATCH',
    body: JSON.stringify({
      activa: true,
      dias_atencion: [2, 3, 4, 5, 6],
      horario_atencion_apertura: '16:00',
      horario_atencion_cierre: '23:00',
    }),
  }))
  expect(await screen.findByText('Horario guardado: miércoles, jueves, viernes, sábado, domingo · 4:00 p. m.–11:00 p. m.')).toBeVisible()
  expect(screen.queryByLabelText('Sede')).not.toBeInTheDocument()
})

it('permite al administrador elegir la sede que configura', async () => {
  const user = userEvent.setup()
  render(<HorarioAtencion user={{ role: 'admin' }} />)
  await waitFor(() => expect(screen.getByLabelText('Sede')).toHaveValue('3'))

  await user.selectOptions(screen.getByLabelText('Sede'), '5')
  await waitFor(() => expect(api).toHaveBeenCalledWith('/branches/5/horario/', {
    auth: false,
    signal: expect.any(AbortSignal),
  }))
  expect(await screen.findByText('Sede Norte')).toBeVisible()
})

it('permite al administrador desactivar la sede desde su horario', async () => {
  const user = userEvent.setup()
  render(<HorarioAtencion user={{ role: 'admin' }} />)
  await waitFor(() => expect(screen.getByLabelText('Sede activa')).toBeChecked())
  await user.click(screen.getByLabelText('Sede activa'))
  await user.click(screen.getByRole('button', { name: 'Guardar horario' }))

  await waitFor(() => expect(api).toHaveBeenCalledWith('/branches/3/horario/', {
    method: 'PATCH',
    body: JSON.stringify({
      activa: false,
      dias_atencion: [2, 3, 4, 5, 6],
      horario_atencion_apertura: '08:00',
      horario_atencion_cierre: '22:00',
    }),
  }))
})
