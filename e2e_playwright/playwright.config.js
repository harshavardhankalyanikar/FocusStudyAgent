// @ts-check
const path = require('path');
const { defineConfig } = require('@playwright/test');

const repoRoot = path.resolve(__dirname, '..');
const pythonExe = path.join(repoRoot, 'python_backend', '.venv', 'Scripts', 'python.exe');
const nodeExe = 'C:\\Users\\ADMIN\\AppData\\Local\\Microsoft\\WinGet\\Packages\\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\\node-v24.20.0-win-x64\\node.exe';

module.exports = defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 45000,
  expect: {
    timeout: 10000
  },
  reporter: [
    ['list'],
    ['html', { open: 'never', outputFolder: 'playwright-report' }],
    ['json', { outputFile: 'test-results.json' }]
  ],
  use: {
    baseURL: 'http://127.0.0.1:3000',
    channel: 'chrome',
    headless: true,
    viewport: { width: 1440, height: 900 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure'
  },
  webServer: [
    {
      command: `"${pythonExe}" -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,
      cwd: path.join(repoRoot, 'python_backend'),
      url: 'http://127.0.0.1:8000/health',
      reuseExistingServer: true,
      timeout: 30000
    },
    {
      command: `"${nodeExe}" src/server.js`,
      cwd: path.join(repoRoot, 'node_server'),
      url: 'http://127.0.0.1:3000/api/health',
      reuseExistingServer: true,
      timeout: 30000
    }
  ]
});
