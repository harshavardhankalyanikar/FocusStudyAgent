const app = require('./app');
const config = require('./config');

const server = app.listen(config.port, config.host, () => {
  console.log(`====================================================`);
  console.log(`FocusStudyAgent Gateway running on http://${config.host}:${config.port}`);
  console.log(`Environment: ${config.env}`);
  console.log(`FastAPI Target: ${config.fastapiBackendUrl}`);
  console.log(`Static Frontend: ${config.frontendDir}`);
  console.log(`====================================================`);
});

// Handle graceful shutdown
function shutdown(signal) {
  console.log(`\nReceived ${signal}. Gracefully shutting down Express gateway...`);
  server.close(() => {
    console.log('Express HTTP server closed.');
    process.exit(0);
  });
  // Force shutdown after 5 seconds if connections linger
  setTimeout(() => {
    console.error('Forced shutdown due to lingering connections.');
    process.exit(1);
  }, 5000);
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));

process.on('unhandledRejection', (reason, promise) => {
  console.error('Unhandled Rejection at:', promise, 'reason:', reason);
});

process.on('uncaughtException', (err) => {
  console.error('Uncaught Exception thrown:', err);
  shutdown('uncaughtException');
});

module.exports = server;
