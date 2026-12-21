import { defineConfig, devices } from '@playwright/test'

/**
 * E2E suite (e2e/). The backend is mocked per test via `page.route`
 * (e2e/support/mockApi.ts), so only the Vite dev server is needed.
 *
 * One-off browser scripts (UX screenshots etc.) live in scripts/playwright/
 * and run with `pnpm exec tsx`, not through this config.
 */
const PORT = Number(process.env.E2E_PORT ?? 5180)

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.ts',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${PORT}`,
    locale: 'pl-PL',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],
  webServer: {
    command: `pnpm exec vite --port ${PORT} --strictPort`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      VITE_ENABLE_BACKEND: 'true',
      VITE_API_PROXY_URL: 'http://127.0.0.1:9',
      VITE_SENTRY_DSN: '',
      VITE_GOOGLE_RECAPTCHA_SITE_KEY: '',
    },
  },
})
