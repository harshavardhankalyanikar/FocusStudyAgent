/**
 * FocusStudyAgent - Sanitized Request Logger
 * Logs incoming HTTP traffic while strictly redacting sensitive fields.
 */

const SENSITIVE_KEYS = new Set([
  'password',
  'old_password',
  'new_password',
  'token',
  'access_token',
  'refresh_token',
  'secret',
  'secret_key',
  'pairing_code',
  'authorization'
]);

function sanitizeObject(obj) {
  if (!obj || typeof obj !== 'object') return obj;
  if (Array.isArray(obj)) return obj.map(sanitizeObject);

  const sanitized = {};
  for (const [key, value] of Object.entries(obj)) {
    if (SENSITIVE_KEYS.has(key.toLowerCase())) {
      sanitized[key] = '[REDACTED]';
    } else if (typeof value === 'object') {
      sanitized[key] = sanitizeObject(value);
    } else {
      sanitized[key] = value;
    }
  }
  return sanitized;
}

function requestLogger(req, res, next) {
  const startTime = Date.now();
  const { method, originalUrl, ip } = req;

  // Intercept finish to calculate response latency
  res.on('finish', () => {
    const duration = Date.now() - startTime;
    const statusCode = res.statusCode;
    const level = statusCode >= 500 ? 'ERROR' : statusCode >= 400 ? 'WARN' : 'INFO';
    const timestamp = new Date().toISOString();

    const logEntry = {
      timestamp,
      level,
      method,
      url: originalUrl,
      status: statusCode,
      durationMs: duration,
      clientIp: ip
    };

    console.log(JSON.stringify(logEntry));
  });

  next();
}

module.exports = {
  requestLogger,
  sanitizeObject
};
