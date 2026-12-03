import { defineConfig } from 'vitest/config'
import base from './vitest.config.js'

export default defineConfig({
  ...base,
  test: { ...base.test, include: ['tests/integration/**/*.test.jsx'], fileParallelism: false, testTimeout: 15000 },
})
