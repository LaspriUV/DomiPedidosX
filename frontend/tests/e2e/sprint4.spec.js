import { expect, test } from '@playwright/test'

async function login(page, user) {
  await page.goto('/login')
  await page.getByLabel('Correo electrónico o usuario').fill(user)
  await page.getByLabel('Contraseña', { exact: true }).fill('ClavePrueba-489!')
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
}

for (const width of [390, 1366]) {
  test(`F1–F4 dashboard, filtros e historial a ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await login(page, 's4.admin')
    await expect(page.getByRole('heading', { name: 'Panel administrativo' })).toBeVisible()
    await page.getByLabel('Sede de cocina').selectOption({ label: 'Demo S4 Centro' })
    await expect(page.getByRole('meter')).toHaveAttribute('value', '50')
    await page.getByRole('button', { name: 'Pedidos', exact: true }).click()
    await page.getByLabel('Sede', { exact: true }).selectOption({ label: 'Demo S4 Centro' })
    await page.getByLabel('Estado', { exact: true }).selectOption('Entregado')
    await page.getByLabel('Zona de entrega').selectOption({ label: 'Zona S4 Centro' })
    await page.getByRole('button', { name: 'Aplicar filtros' }).click()
    await expect(page.getByText('1 resultado · Página 1 de 1')).toBeVisible()
    await page.getByRole('button', { name: /^Ver pedido / }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog')).not.toBeVisible()
    await page.getByRole('button', { name: 'Clientes', exact: true }).click()
    await page.getByLabel('Nombre, teléfono o correo').fill('3004004001')
    await page.getByRole('button', { name: 'Buscar clientes' }).click()
    await page.getByRole('button', { name: 'Ver historial de Ana Demo S4' }).click()
    await expect(page.getByRole('table', { name: 'Historial de pedidos del cliente' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })

  test(`D6 seguimiento accesible, pérdida y recuperación de red a ${width}px`, async ({ page, context }) => {
    await page.setViewportSize({ width, height: 900 })
    await login(page, 's4.cliente@example.org')
    await page.getByRole('button', { name: /Mis pedidos/ }).click()
    const order = page.getByRole('listitem').filter({ has: page.getByText('Recibido', { exact: true }) }).first()
    await order.getByRole('button', { name: /Ver detalle/ }).click()
    await expect(page.getByText('Seguimiento en vivo')).toBeVisible()
    await expect(page.getByRole('timer')).toBeVisible()
    await context.setOffline(true)
    await expect(page.getByText(/Sin conexión/)).toBeVisible()
    await context.setOffline(false)
    await expect(page.getByText('Seguimiento en vivo')).toBeVisible()
    await expect(page.getByRole('list', { name: 'Etapas del pedido' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
