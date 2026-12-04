import test from 'node:test'
import assert from 'node:assert/strict'
import { readSnapshots, secondsLeft, validSnapshot } from '../../src/utils/seguimiento.js'

test('D6 contador usa reloj del servidor y tiempo transcurrido, sin negativos ni cuenta terminal', () => {
  const data = { eta: '2026-12-03T15:02:00Z', hora_servidor: '2026-12-03T15:00:00Z', finalizado: false }
  assert.equal(secondsLeft(data, 30000), 90)
  assert.equal(secondsLeft(data, 200000), 0)
  assert.equal(secondsLeft({ ...data, finalizado: true }, 0), null)
  assert.equal(secondsLeft({ ...data, eta: null }, 0), null)
})

test('D6 lector procesa eventos partidos entre paquetes y varios eventos en el mismo paquete', async () => {
  const parts = ['id: 1\r\nevent: snap', 'shot\r\ndata: {"estado":"Preparando"}\r\n\r\nevent: snapshot\ndata: {"estado":"En Camino"}\n\n']
  const response = new Response(new ReadableStream({ start(controller) {
    parts.forEach(part => controller.enqueue(new TextEncoder().encode(part))); controller.close()
  } }), { headers: { 'Content-Type': 'text/event-stream' } })
  const data = []
  await readSnapshots(response, value => data.push(value))
  assert.deepEqual(data.map(v => v.estado), ['Preparando', 'En Camino'])
})

test('D6 rechaza HTML de un proxy y snapshots ajenos o incompletos', async () => {
  await assert.rejects(() => readSnapshots(new Response('<html>'), () => {}))
  assert.equal(!!validSnapshot({ pedido: { id_pedido: 8 } }, 9), false)
  assert.equal(!!validSnapshot(null, 9), false)
})
