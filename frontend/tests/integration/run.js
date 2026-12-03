import { spawn } from 'node:child_process'
import startServers from '../e2e/servers.js'

// Misma API y PostgreSQL aislado de Playwright; jsdom ejecuta los componentes React.
const stop = await startServers()
try {
  const child = spawn(process.execPath, ['node_modules/vitest/vitest.mjs', 'run', '--config', 'vitest.integration.config.js'], { stdio: 'inherit', env: process.env })
  process.exitCode = await new Promise((resolve, reject) => {
    child.once('error', reject)
    child.once('exit', code => resolve(code ?? 1))
  })
} finally {
  await stop()
}
