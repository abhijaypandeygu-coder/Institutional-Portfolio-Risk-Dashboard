import { defineConfig, devices } from '@playwright/test';

const BACKEND_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8000';
const FRONTEND_URL = process.env.E2E_FRONTEND_URL || 'http://127.0.0.1:5173';

export default defineConfig({
  testDir: './e2e/specs',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  timeout: 45_000,
  expect: {
    timeout: 15_000,
  },
  reporter: [
    ['list'],
    ['html', { outputFolder: 'e2e-report', open: 'never' }],
    ['junit', { outputFile: 'e2e-results/junit-e2e.xml' }],
  ],
  use: {
    baseURL: FRONTEND_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: process.env.E2E_SKIP_WEBSERVER
    ? undefined
    : [
        {
          command: 'python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000',
          cwd: '..',
          port: 8000,
          reuseExistingServer: process.env.E2E_REUSE_SERVER === 'true',
          timeout: 90_000,
          env: {
            ...process.env,
            NO_PROXY: '127.0.0.1,localhost',
            ENVIRONMENT: 'test',
            DATABASE_URL: process.env.E2E_DATABASE_URL || 'sqlite+aiosqlite:///./e2e_test.db',
            SYNC_DATABASE_URL: process.env.E2E_SYNC_DATABASE_URL || 'sqlite:///./e2e_test.db',
          },
        },
        {
          command: 'npx vite --host 127.0.0.1 --port 5173',
          cwd: '.',
          port: 5173,
          reuseExistingServer: process.env.E2E_REUSE_SERVER === 'true',
          timeout: 60_000,
          env: {
            ...process.env,
            NO_PROXY: '127.0.0.1,localhost',
          },
        },
      ],
});
