const helmet = require('helmet');

/**
 * Configure Helmet security headers and content security policies
 */
function configureSecurity(app) {
  // Disable x-powered-by header
  app.disable('x-powered-by');

  // Configure Helmet with relaxed CSP allowing same-origin scripts and local Chart.js
  app.use(
    helmet({
      contentSecurityPolicy: {
        directives: {
          defaultSrc: ["'self'"],
          scriptSrc: ["'self'", "'unsafe-inline'"],
          scriptSrcAttr: ["'unsafe-inline'"],
          styleSrc: ["'self'", "'unsafe-inline'"],
          imgSrc: ["'self'", 'data:', 'https:'],
          connectSrc: ["'self'"],
          fontSrc: ["'self'"],
          objectSrc: ["'none'"],
          mediaSrc: ["'self'"],
          frameSrc: ["'self'", 'https://lookerstudio.google.com', 'https://*.looker.com'],
          upgradeInsecureRequests: process.env.FORCE_HTTPS === 'true' ? [] : null
        }
      },
      crossOriginEmbedderPolicy: false,
      crossOriginResourcePolicy: { policy: 'same-origin' },
      frameguard: { action: 'deny' },
      noSniff: true,
      xssFilter: true
    })
  );
}

module.exports = { configureSecurity };
