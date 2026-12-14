// @ts-check
const { test, expect } = require('@playwright/test');

const RUN_ID = Date.now().toString(36);
const TEST_USER = {
  username: `pw_owner_${RUN_ID}`,
  email: `pw_owner_${RUN_ID}@focusstudy.com`,
  password: 'PlaywrightPass123!'
};

test.describe.serial('FocusStudyAgent Full-Stack Playwright E2E Suite', () => {
  test('1. Standalone login page & Owner registration/login flow', async ({ page }) => {
    await page.goto('/login.html');
    await expect(page).toHaveTitle(/FocusStudyAgent/);

    // Switch to Setup Owner form
    await page.getByText('First time? Setup Owner Account').click();
    await expect(page.locator('#register-box')).toBeVisible();

    await page.locator('#reg-username').fill(TEST_USER.username);
    await page.locator('#reg-email').fill(TEST_USER.email);
    await page.locator('#reg-password').fill(TEST_USER.password);
    await page.locator('#reg-btn').click();

    // After registration, login box becomes active
    await expect(page.locator('#login-box')).toBeVisible();

    await page.locator('#login-username').fill(TEST_USER.username);
    await page.locator('#login-password').fill(TEST_USER.password);
    await page.locator('#login-btn').click();

    // Verify redirect to main dashboard and authenticated sidebar badge
    await page.waitForURL((url) => url.pathname === '/' || url.pathname.endsWith('index.html'));
    await expect(page.locator('#sidebar-user-badge')).toBeVisible();
    await expect(page.locator('#user-display-name')).toHaveText(TEST_USER.username);
  });

  test('2. Dashboard KPIs, connection heartbeat & Chart.js canvas verification', async ({ page }) => {
    await loginViaModal(page);

    await expect(page.locator('#connection-status-text')).toHaveText('Agent Connected');
    await expect(page.locator('#metric-total-usage')).toBeVisible();
    await expect(page.locator('#metric-study-time')).toBeVisible();
    await expect(page.locator('#metric-distracting-usage')).toBeVisible();

    const chartBox = await page.locator('#focus-distribution-chart').boundingBox();
    expect(chartBox).not.toBeNull();
    expect(chartBox.width).toBeGreaterThan(50);
    expect(chartBox.height).toBeGreaterThan(50);
  });

  test('3. Create Educational Resource & Study Schedule via UI modals', async ({ page }) => {
    await loginViaModal(page);

    // Resources Tab
    await page.locator('.nav-link[data-view="resources"]').click();
    await expect(page.locator('#view-resources')).toHaveClass(/active/);

    await page.getByRole('button', { name: /\+ Add Learning Resource/i }).click();
    await expect(page.locator('#modal-add-resource')).toHaveClass(/active/);

    const resourceTitle = `Playwright LeetCode Plan ${RUN_ID}`;
    await page.locator('#res-name').fill(resourceTitle);
    await page.locator('#res-url').fill('https://leetcode.com/studyplan/leetcode-75/');
    await page.locator('#res-category').selectOption('LeetCode');
    await page.locator('#res-subject').fill('Algorithms');
    await page.locator('#res-priority').selectOption('5');
    await page.locator('#form-add-resource button[type="submit"]').click();

    await expect(page.locator('#resources-grid-container')).toContainText(resourceTitle);

    // Schedule Tab
    await page.locator('.nav-link[data-view="schedule"]').click();
    await expect(page.locator('#view-schedule')).toHaveClass(/active/);

    await page.getByRole('button', { name: /\+ Create Study Schedule/i }).click();
    await expect(page.locator('#modal-add-schedule')).toHaveClass(/active/);

    const scheduleLabel = `PW Deep Focus ${RUN_ID}`;
    await page.locator('#sch-subject').fill(scheduleLabel);
    await page.locator('#sch-start-time').fill('09:00');
    await page.locator('#sch-end-time').fill('11:00');
    await page.locator('#sch-break-interval').fill('10');
    await page.locator('#form-add-schedule button[type="submit"]').click();

    await expect(page.locator('#schedules-tbody')).toContainText(scheduleLabel);
  });

  test('4. AI Agent live evaluation & companion pairing code generation', async ({ page }) => {
    await loginViaModal(page);

    // Agent Tab
    await page.locator('.nav-link[data-view="agent"]').click();
    await expect(page.locator('#view-agent')).toHaveClass(/active/);
    await expect(page.locator('#agent-status-badge')).toContainText(/RUNNING|PAUSED|STOPPED/);

    const [evalResponse] = await Promise.all([
      page.waitForResponse((res) => res.url().includes('/api/agent/evaluate') && res.request().method() === 'POST'),
      page.getByRole('button', { name: 'Evaluate Now' }).click()
    ]);
    expect(evalResponse.status()).toBe(200);
    await expect(page.locator('#toast-container')).toContainText('Evaluation complete:');
    await expect(page.locator('#telemetry-latest-decision')).not.toBeEmpty();

    // Settings Tab & Pairing Code
    await page.locator('.nav-link[data-view="settings"]').click();
    await expect(page.locator('#view-settings')).toHaveClass(/active/);
    await page.getByRole('button', { name: 'Pair New Device' }).click();
    await expect(page.locator('#modal-pair-device')).toHaveClass(/active/);
    await page.getByRole('button', { name: 'Generate New Pairing Code' }).click();
    await expect(page.locator('#pairing-code-box')).toHaveText(/^\d{6}$/);
    await page.locator('#modal-pair-device .modal-close-btn').click();
  });

  test('5. Reports Tab, Chart.js graphs & Looker BI / LookML integration', async ({ page }) => {
    await loginViaModal(page);

    await page.locator('.nav-link[data-view="reports"]').click();
    await expect(page.locator('#view-reports')).toHaveClass(/active/);
    await expect(page.locator('#looker-bi-section')).toBeVisible();

    // Verify Chart.js canvases render
    const barBox = await page.locator('#app-usage-bar-chart').boundingBox();
    const lineBox = await page.locator('#weekly-trends-line-chart').boundingBox();
    expect(barBox && barBox.width > 50).toBeTruthy();
    expect(lineBox && lineBox.width > 50).toBeTruthy();

    // Ensure an evaluation decision exists for com.instagram.android (independent of live mobile telemetry)
    await page.evaluate(async () => {
      await window.apiClient.post('/agent/evaluate', { package_name: 'com.instagram.android', force_reevaluation: true });
    });

    // Switch Looker Explore to agent_decisions and verify evaluated record renders
    await page.locator('#looker-explore-select').selectOption('agent_decisions');
    await expect(page.locator('#looker-explore-thead')).toContainText('Rule Triggered');
    await expect(page.locator('#looker-explore-tbody')).toContainText('com.instagram.android');

    // Open LookML Inspector and verify generated LookML model content
    await page.locator('#btn-looker-toggle-lookml').click();
    await expect(page.locator('#looker-lookml-panel')).toBeVisible();
    await expect(page.locator('#looker-lookml-count')).not.toHaveText('0');
    await expect(page.locator('#looker-lookml-code')).toContainText('focus_study_agent');

    // Test CSV Export download via Express Gateway
    const downloadPromise = page.waitForEvent('download');
    await page.locator('#btn-looker-export-csv').click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toBe('focus_study_agent_agent_decisions.csv');

    // Configure Looker Studio link
    await page.locator('#looker-instance-url').fill('https://focusstudy.looker.com');
    await page.locator('#btn-save-looker-config').click();
    await expect(page.locator('#toast-container')).toContainText('Looker configuration updated');
  });

  test('6. Applications Instagram toggle, Agent Stop/Start & Device Revoke UI flows', async ({ page, request }) => {
    await loginViaModal(page);

    // A) Applications tab: Toggle Instagram monitoring OFF then ON reliably
    await page.locator('.nav-link[data-view="applications"]').click();
    await expect(page.locator('#view-applications')).toHaveClass(/active/);

    const instaRow = page.locator('#applications-tbody tr', { hasText: 'com.instagram.android' });
    await expect(instaRow).toBeVisible();
    const instaToggle = instaRow.locator('input[type="checkbox"]');
    const initialChecked = await instaToggle.isChecked();

    await Promise.all([
      page.waitForResponse((res) => res.url().includes('/api/applications/com.instagram.android') && res.request().method() === 'PUT'),
      instaRow.locator('label.switch').click()
    ]);
    await expect(instaToggle).toBeChecked({ checked: !initialChecked });

    await Promise.all([
      page.waitForResponse((res) => res.url().includes('/api/applications/com.instagram.android') && res.request().method() === 'PUT'),
      instaRow.locator('label.switch').click()
    ]);
    await expect(instaToggle).toBeChecked({ checked: initialChecked });

    // B) Agent tab: Stop -> STOPPED, Start -> RUNNING
    await page.locator('.nav-link[data-view="agent"]').click();
    await expect(page.locator('#view-agent')).toHaveClass(/active/);

    await Promise.all([
      page.waitForResponse((res) => res.url().includes('/api/agent/control') && res.status() === 200),
      page.getByRole('button', { name: 'Stop' }).click()
    ]);
    await expect(page.locator('#agent-status-badge')).toHaveText('STOPPED');

    await Promise.all([
      page.waitForResponse((res) => res.url().includes('/api/agent/control') && res.status() === 200),
      page.getByRole('button', { name: 'Start' }).click()
    ]);
    await expect(page.locator('#agent-status-badge')).toHaveText('RUNNING');

    // C) Settings tab: Pair a companion device, verify active list, click Revoke -> removed
    await page.locator('.nav-link[data-view="settings"]').click();
    await expect(page.locator('#view-settings')).toHaveClass(/active/);

    await page.getByRole('button', { name: 'Pair New Device' }).click();
    await page.getByRole('button', { name: 'Generate New Pairing Code' }).click();
    await expect(page.locator('#pairing-code-box')).toHaveText(/^\d{6}$/);
    const code = (await page.locator('#pairing-code-box').textContent()).trim();
    await page.locator('#modal-pair-device .modal-close-btn').click();

    const regRes = await request.post('http://127.0.0.1:3000/api/devices/register', {
      data: {
        pairing_code: code,
        device_name: `PW Vivo Companion ${RUN_ID}`,
        device_fingerprint: `hw_pw_vivo_${RUN_ID}`,
        model: 'vivo I2404',
        android_version: '14'
      }
    });
    expect(regRes.status()).toBe(200);

    await page.locator('.nav-link[data-view="agent"]').click();
    await page.locator('.nav-link[data-view="settings"]').click();
    const deviceCard = page.locator('#settings-devices-list > div', { hasText: `PW Vivo Companion ${RUN_ID}` });
    await expect(deviceCard).toBeVisible();

    await Promise.all([
      page.waitForResponse((res) => res.url().includes('/api/devices/') && res.request().method() === 'DELETE' && res.status() === 200),
      deviceCard.getByRole('button', { name: 'Revoke' }).click()
    ]);
    await expect(deviceCard).toBeHidden();
  });
});

async function loginViaModal(page) {
  await page.goto('/');
  const modal = page.locator('#modal-auth');
  if (await modal.evaluate((el) => el.classList.contains('active'))) {
    await page.locator('#login-username').fill(TEST_USER.username);
    await page.locator('#login-password').fill(TEST_USER.password);
    await page.locator('#auth-login-box button[type="submit"]').click();
    await expect(modal).not.toHaveClass(/active/);
  }
  await expect(page.locator('#sidebar-user-badge')).toBeVisible();
}
