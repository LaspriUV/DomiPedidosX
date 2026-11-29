import { execFileSync, spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

export default async function startServers() {
  const python = process.env.DOMI_PYTHON || 'python'
  const script = fileURLToPath(new URL('../../../backend/orders/tests/e2e_server.py', import.meta.url))
  const name = 'test_domi_e2e_' + randomUUID().replaceAll('-', '')
  const env = { ...process.env, DOMI_E2E_NAME: name, PYTHONUNBUFFERED: '1' }
  const backend = spawn(python, [script], { env, stdio: ['ignore', 'pipe', 'inherit'] })
  const lines = createInterface({ input: backend.stdout })
  const stopped = new Promise(resolve => backend.once('close', resolve))
  let vite
  let deadline
  async function closeServers() {
    await vite?.close()
    backend.kill()
    await stopped
    execFileSync(python, [script, '--cleanup'], { env, stdio: 'inherit' })
  }

  try {
    // Django comunica el puerto real una vez que ha creado los datos y enlazado el socket.
    const port = await new Promise((resolve, reject) => {
      backend.once('error', reject)
      backend.once('exit', code => reject(new Error(`El servidor de ensayo terminó (${code}).`)))
      deadline = setTimeout(() => reject(new Error('Django tardó más de 90 segundos en arrancar.')), 90000)
      lines.on('line', line => {
        const ready = /^DOMI_READY=(\d+)$/.exec(line)
        if (ready) resolve(ready[1])
      })
    })
    process.env.VITE_API_URL = `http://127.0.0.1:${port}/api`
    vite = await createServer({ server: {
      host: '127.0.0.1', port: Number(process.env.DOMI_E2E_WEB_PORT || 5173), strictPort: true,
    } })
    await vite.listen()
    return closeServers
  } catch (error) {
    await closeServers()
    throw error
  } finally {
    clearTimeout(deadline)
  }
}
