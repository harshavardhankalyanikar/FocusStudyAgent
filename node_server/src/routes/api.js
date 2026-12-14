const express = require('express');
const router = express.Router();
const config = require('../config');
const { apiLimiter, authLimiter } = require('../middleware/rateLimiter');
const {
  validateRegister,
  validateLogin,
  validateStudyResource,
  validateSchedule,
  validateAppUpdate
} = require('../middleware/validator');
const { proxyToFastAPI } = require('../services/fastapiProxy');

// Apply general API rate limiter to all /api routes
router.use(apiLimiter);

/**
 * Health Check: Verifies Gateway and attempts pinging FastAPI backend
 */
router.get('/health', async (req, res) => {
  let backendHealth = 'UNREACHABLE';
  let backendResponse = null;

  try {
    const backendRes = await fetch(`${config.fastapiBackendUrl}/health`, {
      signal: AbortSignal.timeout(2000)
    });
    if (backendRes.ok) {
      backendHealth = 'HEALTHY';
      backendResponse = await backendRes.json().catch(() => ({}));
    }
  } catch (err) {
    backendHealth = 'UNREACHABLE';
  }

  res.status(backendHealth === 'HEALTHY' ? 200 : 503).json({
    status: 'UP',
    gateway: {
      uptime_seconds: process.uptime(),
      timestamp: new Date().toISOString()
    },
    backend: {
      url: config.fastapiBackendUrl,
      status: backendHealth,
      details: backendResponse
    }
  });
});

/* ==========================================
   AUTHENTICATION ROUTES
   ========================================== */
router.post('/auth/register', authLimiter, validateRegister, (req, res) => {
  return proxyToFastAPI(req, res, '/auth/register');
});

router.post('/auth/login', authLimiter, validateLogin, (req, res) => {
  return proxyToFastAPI(req, res, '/auth/login');
});

router.post('/auth/logout', (req, res) => {
  return proxyToFastAPI(req, res, '/auth/logout');
});

router.post('/auth/refresh', (req, res) => {
  return proxyToFastAPI(req, res, '/auth/refresh');
});

router.post('/auth/change-password', (req, res) => {
  return proxyToFastAPI(req, res, '/auth/change-password');
});

/* ==========================================
   DASHBOARD ROUTE
   ========================================== */
router.get('/dashboard', (req, res) => {
  return proxyToFastAPI(req, res, '/dashboard');
});

/* ==========================================
   APPLICATION MANAGEMENT ROUTES
   ========================================== */
router.get('/applications', (req, res) => {
  return proxyToFastAPI(req, res, '/applications');
});

router.put('/applications/:id', validateAppUpdate, (req, res) => {
  return proxyToFastAPI(req, res, `/applications/${req.params.id}`);
});

/* ==========================================
   STUDY RESOURCES ROUTES
   ========================================== */
router.get('/study/resources', (req, res) => {
  return proxyToFastAPI(req, res, '/study/resources');
});

router.post('/study/resources', validateStudyResource, (req, res) => {
  return proxyToFastAPI(req, res, '/study/resources');
});

router.put('/study/resources/:id', (req, res) => {
  return proxyToFastAPI(req, res, `/study/resources/${req.params.id}`);
});

router.delete('/study/resources/:id', (req, res) => {
  return proxyToFastAPI(req, res, `/study/resources/${req.params.id}`);
});

/* ==========================================
   STUDY SCHEDULES ROUTES
   ========================================== */
router.get('/study/schedules', (req, res) => {
  return proxyToFastAPI(req, res, '/study/schedules');
});

router.post('/study/schedules', validateSchedule, (req, res) => {
  return proxyToFastAPI(req, res, '/study/schedules');
});

router.put('/study/schedules/:id', (req, res) => {
  return proxyToFastAPI(req, res, `/study/schedules/${req.params.id}`);
});

router.delete('/study/schedules/:id', (req, res) => {
  return proxyToFastAPI(req, res, `/study/schedules/${req.params.id}`);
});

/* ==========================================
   STUDY SESSIONS ROUTES
   ========================================== */
router.post('/study/sessions/start', (req, res) => {
  return proxyToFastAPI(req, res, '/study/sessions/start');
});

router.post('/study/sessions/end', (req, res) => {
  return proxyToFastAPI(req, res, '/study/sessions/end');
});

/* ==========================================
   AGENT TELEMETRY & CONTROL ROUTES
   ========================================== */
router.get('/agent/status', (req, res) => {
  return proxyToFastAPI(req, res, '/agent/status');
});

router.post('/agent/control', (req, res) => {
  return proxyToFastAPI(req, res, '/agent/control');
});

router.post('/agent/evaluate', (req, res) => {
  return proxyToFastAPI(req, res, '/agent/evaluate');
});

router.get('/agent/decisions', (req, res) => {
  return proxyToFastAPI(req, res, '/agent/decisions');
});

router.post('/agent/actions/:id/acknowledge', (req, res) => {
  return proxyToFastAPI(req, res, `/agent/actions/${req.params.id}/acknowledge`);
});

/* ==========================================
   DEVICE PAIRING & MANAGEMENT ROUTES
   ========================================== */
router.get('/devices', (req, res) => {
  return proxyToFastAPI(req, res, '/devices');
});

router.post('/devices/pair', (req, res) => {
  return proxyToFastAPI(req, res, '/devices/pair');
});

router.post('/devices/register', (req, res) => {
  return proxyToFastAPI(req, res, '/devices/register');
});

router.delete('/devices/:id', (req, res) => {
  return proxyToFastAPI(req, res, `/devices/${req.params.id}`);
});

/* ==========================================
   REPORTS & USAGE ROUTES
   ========================================== */
router.get('/reports/daily', (req, res) => {
  return proxyToFastAPI(req, res, '/reports/daily');
});

router.get('/reports/weekly', (req, res) => {
  return proxyToFastAPI(req, res, '/reports/weekly');
});

router.get('/reports/looker/*', (req, res) => {
  return proxyToFastAPI(req, res);
});

router.put('/reports/looker/config', (req, res) => {
  return proxyToFastAPI(req, res, '/reports/looker/config');
});

router.post('/usage/report', (req, res) => {
  return proxyToFastAPI(req, res, '/usage/report');
});

router.get('/usage/daily', (req, res) => {
  return proxyToFastAPI(req, res, '/usage/daily');
});

/* ==========================================
   FALLBACK WILDCARD PROXY FOR OTHER /api/*
   ========================================== */
router.all('*', (req, res) => {
  return proxyToFastAPI(req, res);
});

module.exports = router;
