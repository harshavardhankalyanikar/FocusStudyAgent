const { test, describe, before, after } = require('node:test');
const assert = require('node:assert');
const http = require('node:http');
const app = require('../src/app');
const config = require('../src/config');

describe('Node.js Express Gateway Suite', () => {
  let gatewayServer;
  let gatewayPort;
  let mockBackendServer;
  let mockBackendPort;
  let lastBackendReceivedHeaders = null;
  let lastBackendReceivedBody = null;

  before(async () => {
    // 1. Start Mock FastAPI Backend on ephemeral port
    mockBackendServer = http.createServer((req, res) => {
      lastBackendReceivedHeaders = req.headers;
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          lastBackendReceivedBody = body ? JSON.parse(body) : null;
        } catch {
          lastBackendReceivedBody = body;
        }

        if (req.url === '/health') {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ status: 'HEALTHY', version: '1.0.0' }));
        }

        if (req.url === '/dashboard') {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({
            total_usage_today_minutes: 120,
            distracting_usage_today_minutes: 45,
            total_study_time_minutes: 75
          }));
        }

        if (req.url === '/auth/login') {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({
            access_token: 'mock_jwt_access_token_123',
            token_type: 'bearer',
            user: { username: 'testowner', role: 'OWNER' }
          }));
        }

        if (req.url === '/agent/status') {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({
            status: 'RUNNING',
            current_app: 'com.android.chrome'
          }));
        }

        // Unmatched backend route
        res.writeHead(404, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ success: false, error: 'Not Found', code: 'ROUTE_NOT_FOUND' }));
      });
    });

    await new Promise(resolve => mockBackendServer.listen(0, '127.0.0.1', resolve));
    mockBackendPort = mockBackendServer.address().port;
    config.fastapiBackendUrl = `http://127.0.0.1:${mockBackendPort}`;

    // 2. Start Gateway Server on ephemeral port
    gatewayServer = http.createServer(app);
    await new Promise(resolve => gatewayServer.listen(0, '127.0.0.1', resolve));
    gatewayPort = gatewayServer.address().port;
  });

  after(async () => {
    if (gatewayServer) await new Promise(resolve => gatewayServer.close(resolve));
    if (mockBackendServer) await new Promise(resolve => mockBackendServer.close(resolve));
  });

  test('1. Static File Serving: Serves index.html and styles.css', async () => {
    const resHtml = await fetch(`http://127.0.0.1:${gatewayPort}/`);
    assert.strictEqual(resHtml.status, 200);
    const htmlText = await resHtml.text();
    assert.match(htmlText, /<title>FocusStudyAgent/);

    const resCss = await fetch(`http://127.0.0.1:${gatewayPort}/css/styles.css`);
    assert.strictEqual(resCss.status, 200);
    const cssText = await resCss.text();
    assert.match(cssText, /--bg-dark/);
  });

  test('2. Security Headers: Verifies Helmet headers are enforced', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/`);
    assert.strictEqual(res.headers.get('x-frame-options'), 'DENY');
    assert.strictEqual(res.headers.get('x-content-type-options'), 'nosniff');
    assert.ok(res.headers.get('content-security-policy'));
    assert.strictEqual(res.headers.get('x-powered-by'), null); // Must be disabled
  });

  test('3. Request Validation: Rejects invalid registration payload', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: 'ab', email: 'invalid-email', password: '123' })
    });
    assert.strictEqual(res.status, 400);
    const data = await res.json();
    assert.strictEqual(data.success, false);
    assert.strictEqual(data.code, 'VALIDATION_ERROR');
  });

  test('4. Request Validation: Rejects invalid study resource URL', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/study/resources`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: 'Test', url: 'not_a_valid_url', subject: 'Math', priority: 3 })
    });
    assert.strictEqual(res.status, 400);
    const data = await res.json();
    assert.strictEqual(data.success, false);
    assert.strictEqual(data.field, 'url');
  });

  test('5. Request Validation: Rejects schedule where start_time >= end_time', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/study/schedules`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ subject: 'Algorithms', start_time: '18:00', end_time: '17:00' })
    });
    assert.strictEqual(res.status, 400);
    const data = await res.json();
    assert.strictEqual(data.success, false);
    assert.strictEqual(data.field, 'start_time');
  });

  test('6. API Proxying & Health Check: Forwards to FastAPI and checks health', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/health`);
    assert.strictEqual(res.status, 200);
    const data = await res.json();
    assert.strictEqual(data.status, 'UP');
    assert.strictEqual(data.backend.status, 'HEALTHY');
  });

  test('7. API Proxying: Forwards dashboard data from FastAPI', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/dashboard`);
    assert.strictEqual(res.status, 200);
    const data = await res.json();
    assert.strictEqual(data.total_usage_today_minutes, 120);
    assert.strictEqual(data.distracting_usage_today_minutes, 45);
  });

  test('8. Authentication Header Forwarding: Preserves Bearer token to FastAPI', async () => {
    const testToken = 'Bearer valid_mock_token_abc_999';
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/agent/status`, {
      headers: { 'Authorization': testToken }
    });
    assert.strictEqual(res.status, 200);
    assert.strictEqual(lastBackendReceivedHeaders['authorization'], testToken);
  });

  test('9. Centralized Error Handling: Unmatched API route returns structured 404', async () => {
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/unknown-service-path`);
    assert.strictEqual(res.status, 404);
    const data = await res.json();
    assert.strictEqual(data.success, false);
    assert.strictEqual(data.code, 'ROUTE_NOT_FOUND');
  });

  test('10. Backend Connection Failure: Handles unreachable FastAPI gracefully', async () => {
    // Point gateway to an offline port
    config.fastapiBackendUrl = 'http://127.0.0.1:59999';
    const res = await fetch(`http://127.0.0.1:${gatewayPort}/api/dashboard`);
    assert.strictEqual(res.status, 502);
    const data = await res.json();
    assert.strictEqual(data.success, false);
    assert.strictEqual(data.code, 'BACKEND_UNAVAILABLE');
  });
});
