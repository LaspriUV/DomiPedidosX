import { defineConfig } from '@playwright/test'
const browserName = process.env.DOMI_BROWSER || 'chromium'
const baseURL = `http://127.0.0.1:${process.env.DOMI_E2E_WEB_PORT || '5173'}`
export default defineConfig({
  globalSetup: './tests/e2e/servers.js',
  testDir: './tests/e2e', fullyParallel: false, workers: 1, timeout: 30000,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: { baseURL, browserName, viewport: { width: 1365, height: 900 },
    launchOptions: browserName === 'chromium' && process.env.DOMI_CHROMIUM ? { executablePath: process.env.DOMI_CHROMIUM } : {},
    screenshot: 'only-on-failure', trace: 'retain-on-failure' },
})
