const path = require('path');
const dotenv = require('dotenv');

// Load environment variables from project root .env if it exists
const rootEnvPath = path.resolve(__dirname, '../../../.env');
dotenv.config({ path: rootEnvPath });

module.exports = {
  env: process.env.NODE_ENV || 'development',
  port: parseInt(process.env.PORT, 10) || 3000,
  host: process.env.HOST || '0.0.0.0',
  fastapiBackendUrl: (process.env.FASTAPI_BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/$/, ''),
  rateLimit: {
    windowMs: parseInt(process.env.RATE_LIMIT_WINDOW_MS, 10) || 15 * 60 * 1000, // 15 mins
    maxRequests: parseInt(process.env.RATE_LIMIT_MAX_REQUESTS, 10) || 100,
    authMaxRequests: 20 // Stricter limit for login/register endpoints
  },
  proxyTimeoutMs: 10000, // 10 second timeout for FastAPI proxying
  frontendDir: path.resolve(__dirname, '../../../frontend')
};
