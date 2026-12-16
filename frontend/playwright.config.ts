import { defineConfig } from '@playwright/test';
import { BASE_URL } from './e2e/env.ts';

// Run through `npm run e2e`, which builds the frontend first. The backend serves frontend/dist.
export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.ts',
  outputDir: 'test-results',
  reporter: [['list'], ['html', { open: 'never' }]],
  fullyParallel: false,
  workers: 1,
  globalSetup: './e2e/global-setup.ts',
  // E2E_CHANNEL=chrome (or msedge) uses an installed browser instead of the downloaded Chromium.
  use: { baseURL: BASE_URL, locale: 'ar-EG', trace: 'retain-on-failure', channel: process.env['E2E_CHANNEL'] },
  webServer: {
    command: 'node e2e/start-backend.ts',
    url: `${BASE_URL}/api/health`,
    reuseExistingServer: false,
    timeout: 120_000,
    stdout: 'pipe',
    stderr: 'pipe',
  },
});
