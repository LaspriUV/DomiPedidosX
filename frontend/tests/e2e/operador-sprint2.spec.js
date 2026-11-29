import { test, expect } from '@playwright/test'

test('HU-C11 y HU-H2: el operador crea a domicilio desde su panel móvil', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.route('https://placehold.co/**', route => route.abort())
  await page.route('https://fonts.googleapis.com/**', route => route.abort())
  await page.goto('/login')
  await page.getByLabel('Correo electrónico o usuario').fill('operador')
  await page.getByLabel('Contraseña', { exact: true }).fill('ClavePrueba-489!')
  const perfil = page.waitForResponse(res => res.url().endsWith('/api/me/') && res.ok())
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
  const operador = await (await perfil).json()
  await page.getByRole('button', { name: 'Panel operador' }).click()
  await page.getByRole('button', { name: 'Crear pedido', exact: true }).click()
  const clientes = page.getByLabel('Cliente registrado')
  await clientes.selectOption({ label: 'Cliente Prueba · cliente@example.org' })
  await page.getByLabel('Tipo de entrega').selectOption('domicilio')
  await expect(page.getByLabel('Dirección de entrega')).toHaveValue('Calle de prueba 12')
  await page.getByLabel('Dirección de entrega').fill('Calle 19 # 14-28')
  await page.getByLabel('Método de pago').selectOption('transferencia')
  await page.getByRole('button', { name: 'Agregar Limonada natural' }).click()
  await page.getByLabel('Cantidad de Limonada natural').selectOption('2')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  const creacion = page.waitForResponse(res => res.url().endsWith('/api/management/orders/') && res.request().method() === 'POST')
  await page.getByRole('button', { name: 'Registrar pedido' }).click()
  const respuesta = await creacion
  expect(respuesta.status()).toBe(201)
  const pedido = await respuesta.json()
  expect(pedido).toMatchObject({
    sede: operador.sede, operador_creador: operador.id, modalidad: 'domicilio',
    metodo_pago: 'transferencia', direccion_entrega: 'Calle 19 # 14-28',
    estado_pedido: 'Pendiente', detalles: [expect.objectContaining({ cantidad: 2 })],
  })
  await expect(page.getByRole('heading', { name: `Pedido #${pedido.id_pedido} registrado` })).toBeVisible()
  await expect(page.getByText('Transferencia', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Volver al panel' }).click()
  await expect(page.getByRole('button', { name: 'Crear pedido' })).toBeVisible()
})
