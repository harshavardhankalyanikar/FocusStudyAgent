const path = require('path');
const express = require('express');
const cors = require('cors');
const config = require('./config');
const { configureSecurity } = require('./middleware/security');
const { requestLogger } = require('./middleware/logger');
const { errorHandler, notFoundHandler } = require('./middleware/errorHandler');
const apiRouter = require('./routes/api');

const app = express();

// Trust proxy and disable weak ETag caching on dynamic API responses
app.set('trust proxy', 1);
app.set('etag', false);

// Apply Helmet security headers
configureSecurity(app);

// CORS configuration
app.use(
  cors({
    origin: (origin, callback) => {
      // Allow requests with no origin (like mobile apps, curl, or same-origin browser requests)
      if (!origin || origin.startsWith('http://localhost') || origin.startsWith('http://127.0.0.1')) {
        return callback(null, true);
      }
      return callback(null, true);
    },
    credentials: true
  })
);

// Body parsing middleware
app.use(express.json({ limit: '1mb' }));
app.use(express.urlencoded({ extended: true, limit: '1mb' }));

// Redacted request logging
app.use(requestLogger);

// Serve static frontend assets
const frontendDir = config.frontendDir;
app.use(express.static(path.join(frontendDir, 'public')));
app.use('/css', express.static(path.join(frontendDir, 'css')));
app.use('/js', express.static(path.join(frontendDir, 'js')));
app.use('/assets', express.static(path.join(frontendDir, 'assets')));

// Mount API Gateway routes
app.use('/api', apiRouter);

// Fallback to index.html for client-side navigation
app.get('*', (req, res, next) => {
  if (req.originalUrl.startsWith('/api')) {
    return next();
  }
  res.sendFile(path.join(frontendDir, 'public', 'index.html'));
});

// 404 Not Found handler for unmatched API routes
app.use(notFoundHandler);

// Centralized error handler
app.use(errorHandler);

module.exports = app;
