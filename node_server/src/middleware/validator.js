/**
 * FocusStudyAgent - Request Validation Middleware
 */

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const TIME_REGEX = /^([01]\d|2[0-3]):([0-5]\d)$/;

function sendValidationError(res, message, field = null) {
  return res.status(400).json({
    success: false,
    error: message,
    field,
    code: 'VALIDATION_ERROR'
  });
}

function validateRegister(req, res, next) {
  const { username, email, password } = req.body || {};
  if (!username || typeof username !== 'string' || username.trim().length < 3) {
    return sendValidationError(res, 'Username must be at least 3 characters long.', 'username');
  }
  if (!email || typeof email !== 'string' || !EMAIL_REGEX.test(email)) {
    return sendValidationError(res, 'A valid email address is required.', 'email');
  }
  if (!password || typeof password !== 'string' || password.length < 8) {
    return sendValidationError(res, 'Password must be at least 8 characters long.', 'password');
  }
  next();
}

function validateLogin(req, res, next) {
  const { username, password } = req.body || {};
  if (!username || typeof username !== 'string') {
    return sendValidationError(res, 'Username is required.', 'username');
  }
  if (!password || typeof password !== 'string') {
    return sendValidationError(res, 'Password is required.', 'password');
  }
  next();
}

function validateStudyResource(req, res, next) {
  const { name, url, subject, priority } = req.body || {};
  if (!name || typeof name !== 'string' || name.trim().length === 0) {
    return sendValidationError(res, 'Resource name is required.', 'name');
  }
  if (!url || typeof url !== 'string') {
    return sendValidationError(res, 'Resource URL is required.', 'url');
  }
  try {
    const parsed = new URL(url);
    if (!['http:', 'https:'].includes(parsed.protocol)) {
      return sendValidationError(res, 'URL protocol must be http: or https:', 'url');
    }
  } catch {
    return sendValidationError(res, 'Invalid URL format.', 'url');
  }
  if (priority !== undefined) {
    const p = parseInt(priority, 10);
    if (isNaN(p) || p < 1 || p > 5) {
      return sendValidationError(res, 'Priority must be an integer between 1 and 5.', 'priority');
    }
  }
  next();
}

function validateSchedule(req, res, next) {
  const { subject, start_time, end_time, break_interval_minutes } = req.body || {};
  if (!subject || typeof subject !== 'string' || subject.trim().length === 0) {
    return sendValidationError(res, 'Subject is required.', 'subject');
  }
  if (!start_time || !TIME_REGEX.test(start_time)) {
    return sendValidationError(res, 'Start time must be in HH:MM format (24-hour).', 'start_time');
  }
  if (!end_time || !TIME_REGEX.test(end_time)) {
    return sendValidationError(res, 'End time must be in HH:MM format (24-hour).', 'end_time');
  }
  if (start_time >= end_time) {
    return sendValidationError(res, 'Start time must be strictly before end time.', 'start_time');
  }
  if (break_interval_minutes !== undefined) {
    const b = parseInt(break_interval_minutes, 10);
    if (isNaN(b) || b < 0 || b > 120) {
      return sendValidationError(res, 'Break interval must be between 0 and 120 minutes.', 'break_interval_minutes');
    }
  }
  next();
}

function validateAppUpdate(req, res, next) {
  const { classification, daily_limit_minutes, is_monitored } = req.body || {};
  const validClasses = ['DISTRACTING', 'EDUCATIONAL', 'UNRESTRICTED'];
  if (classification !== undefined && !validClasses.includes(classification)) {
    return sendValidationError(res, `Classification must be one of: ${validClasses.join(', ')}`, 'classification');
  }
  if (daily_limit_minutes !== undefined) {
    const lim = parseInt(daily_limit_minutes, 10);
    if (isNaN(lim) || lim < 0) {
      return sendValidationError(res, 'Daily limit must be a non-negative integer.', 'daily_limit_minutes');
    }
  }
  if (is_monitored !== undefined && typeof is_monitored !== 'boolean') {
    return sendValidationError(res, 'is_monitored must be a boolean value.', 'is_monitored');
  }
  next();
}

module.exports = {
  validateRegister,
  validateLogin,
  validateStudyResource,
  validateSchedule,
  validateAppUpdate
};
