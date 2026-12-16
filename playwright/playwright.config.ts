import { defineConfig, devices } from '@playwright/test';
// Simulated payer UI/API target; set BASE_URL to a running lab app. No results claimed without a run.
export default defineConfig({
  testDir: './tests', fullyParallel: true, retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 4 : undefined, // sharding: npx playwright test --shard=1/4
  reporter: [['html'], ['junit', { outputFile: 'results/junit.xml' }], ['list']],
  use: { baseURL: process.env.BASE_URL ?? 'http://localhost:8000', trace: 'on-first-retry' },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],
});
