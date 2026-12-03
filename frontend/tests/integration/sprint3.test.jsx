import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from '../../src/App.jsx'
import { api } from '../../src/api.js'

const button = name => screen.getByRole('button', { name, exact: true })
beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  window.history.replaceState({}, '', '/login')
  window.scrollTo = vi.fn()
})

async function login(username) {
  const user = userEvent.setup()
  render(<App />)
  await user.type(screen.getByLabelText('Correo electrónico o usuario'), username)
  await user.type(screen.getByLabelText('Contraseña', { exact: true }), 'ClavePrueba-489!')
  await user.click(button('Iniciar sesión'))
  return user
}

it('B12/B15 login real, aviso por sede, ajuste persistido y retirada de alerta', async () => {
  const user = await login('s3.operador')
  await user.click(await screen.findByRole('button', { name: 'Panel operador', exact: true }))
  await user.click(await screen.findByRole('button', { name: 'Ver alertas de stock' }))
  expect(screen.getByRole('heading', { name: 'Pizza S3 Centro' })).toBeVisible()
  expect(screen.getByText('Demo S3 Centro')).toBeVisible()
  await user.click(button('Reabastecer inventario'))
  await user.click(await screen.findByRole('button', { name: 'Editar', exact: true }))
  await user.clear(await screen.findByLabelText('CANTIDAD DISPONIBLE'))
  await user.type(screen.getByLabelText('CANTIDAD DISPONIBLE'), '30')
  await user.click(button('Guardar cambios'))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  const inventory = await api('/management/inventory/')
  expect(inventory[0].cantidad_disponible).toBe(30)
  expect(inventory[0].actualizado_en).toBeTruthy()
  await user.click(button('Panel operador'))
  await user.click(await screen.findByRole('button', { name: 'Notificaciones', exact: true }))
  expect(await screen.findByText('No hay productos en el mínimo de stock.')).toBeVisible()
  expect(await api('/management/inventory/alerts/')).toEqual([])
})

it('E11 bloquea dirección fuera de cobertura y confirma al corregir sin perder productos', async () => {
  const user = await login('s3.cliente@example.org')
  const picker = await screen.findByRole('combobox', { name: 'Sede del menú' })
  await screen.findByRole('option', { name: 'Demo S3 Centro' })
  const value = within(picker).getByRole('option', { name: 'Demo S3 Centro' }).value
  await user.selectOptions(picker, value)
  await waitFor(() => expect(button('Agregar Pizza S3 Centro')).toBeEnabled())
  await user.click(button('Agregar Pizza S3 Centro'))
  await user.click(button('Continuar pedido'))
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
  const before = (await api('/orders/')).length
  await user.clear(screen.getByLabelText('Dirección de entrega'))
  await user.type(screen.getByLabelText('Dirección de entrega'), 'Bogotá, prueba fuera de zona')
  await user.type(screen.getByLabelText('Latitud de entrega'), '4.711')
  await user.type(screen.getByLabelText('Longitud de entrega'), '-74.072')
  expect(await screen.findByRole('alert')).toHaveTextContent('fuera de la zona de cobertura')
  expect(button('Confirmar pedido')).toBeDisabled()
  expect((await api('/orders/')).length).toBe(before)
  await user.clear(screen.getByLabelText('Dirección de entrega'))
  await user.type(screen.getByLabelText('Dirección de entrega'), 'Centro de Cali, punto de prueba S3')
  await user.type(screen.getByLabelText('Latitud de entrega'), '3.4516')
  await user.type(screen.getByLabelText('Longitud de entrega'), '-76.532')
  await waitFor(() => expect(button('Confirmar pedido')).toBeEnabled())
  await user.click(button('Confirmar pedido'))
  expect(await screen.findByText('Recibido', { exact: true })).toBeVisible()
  expect((await api('/orders/')).length).toBe(before + 1)
})

it('E13 capacidad real bloquea y cambia al menú de una alternativa conservando el carrito original', async () => {
  const user = await login('s3.cliente@example.org')
  const picker = await screen.findByRole('combobox', { name: 'Sede del menú' })
  await screen.findByRole('option', { name: 'Demo S3 Saturada' })
  const full = within(picker).getByRole('option', { name: 'Demo S3 Saturada' }).value
  await user.selectOptions(picker, full)
  await waitFor(() => expect(button('Agregar Pizza S3 Saturada')).toBeEnabled())
  await user.click(button('Agregar Pizza S3 Saturada'))
  await user.click(button('Continuar pedido'))
  expect(await screen.findByRole('alert')).toHaveTextContent('alcanzó su capacidad')
  expect(button('Confirmar pedido')).toBeDisabled()
  const count = (await api('/orders/')).length
  await user.click(button('Ver menú de Demo S3 Centro'))
  expect(await screen.findByRole('heading', { name: 'Pizza S3 Centro', exact: true })).toBeVisible()
  await user.selectOptions(picker, full)
  await waitFor(() => expect(screen.getByRole('complementary', { name: /^Mi pedido/ })).toHaveTextContent('1 unidad'))
  expect((await api('/orders/')).length).toBe(count)
})
