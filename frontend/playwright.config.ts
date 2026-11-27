import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  timeout: 100000,
  use: {
    baseURL: process.env.FORGE_TEST_URL ?? 'http://127.0.0.1:8000',
    viewport: { width: 1440, height: 1000 },
    launchOptions: process.env.FORGE_CHROMIUM ? { executablePath: process.env.FORGE_CHROMIUM } : {},
  },
})
