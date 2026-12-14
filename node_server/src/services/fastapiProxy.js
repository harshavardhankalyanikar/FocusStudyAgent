const config = require('../config');

/**
 * HTTP Proxy Service to forward requests from Node Express Gateway to Python FastAPI
 */
async function proxyToFastAPI(req, res, targetPath = null, options = {}) {
  const path = targetPath || req.originalUrl.replace(/^\/api/, '');
  const url = `${config.fastapiBackendUrl}${path.startsWith('/') ? path : `/${path}`}`;
  const timeoutMs = options.timeoutMs || config.proxyTimeoutMs;

  const headers = {};
  // Forward critical client headers
  if (req.headers['authorization']) headers['authorization'] = req.headers['authorization'];
  if (req.headers['content-type']) headers['content-type'] = req.headers['content-type'];
  if (req.headers['accept']) headers['accept'] = req.headers['accept'];
  headers['x-forwarded-for'] = req.ip || req.socket.remoteAddress;
  headers['x-gateway'] = 'FocusStudyAgent-Express';

  const fetchOptions = {
    method: req.method,
    headers,
    signal: AbortSignal.timeout(timeoutMs)
  };

  // Forward JSON body for mutating methods (preserving empty {} JSON payloads)
  const hasJsonContent = (req.headers['content-type'] || '').includes('application/json');
  if (
    ['POST', 'PUT', 'PATCH', 'DELETE'].includes(req.method) &&
    req.body !== undefined &&
    (Object.keys(req.body).length > 0 || hasJsonContent)
  ) {
    fetchOptions.body = typeof req.body === 'string' ? req.body : JSON.stringify(req.body);
    headers['content-type'] = 'application/json';
  }

  try {
    const backendRes = await fetch(url, fetchOptions);

    // Forward status code and disable stale caching on dynamic API endpoints
    res.status(backendRes.status);
    res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate');
    res.setHeader('Pragma', 'no-cache');

    // Forward headers
    const contentType = backendRes.headers.get('content-type');
    if (contentType) res.setHeader('content-type', contentType);
    const contentDisposition = backendRes.headers.get('content-disposition');
    if (contentDisposition) res.setHeader('content-disposition', contentDisposition);

    const data = await backendRes.text();
    return res.send(data);
  } catch (err) {
    if (err.name === 'TimeoutError' || err.name === 'AbortError') {
      return res.status(504).json({
        success: false,
        error: `Gateway timed out waiting for Python backend after ${timeoutMs}ms.`,
        code: 'GATEWAY_TIMEOUT'
      });
    }

    if (err.cause && (err.cause.code === 'ECONNREFUSED' || err.cause.code === 'ECONNRESET')) {
      return res.status(502).json({
        success: false,
        error: 'Python FastAPI backend service is currently unreachable. Ensure the backend is running.',
        code: 'BACKEND_UNAVAILABLE'
      });
    }

    return res.status(502).json({
      success: false,
      error: `Proxy forwarding error: ${err.message}`,
      code: 'PROXY_ERROR'
    });
  }
}

module.exports = {
  proxyToFastAPI
};
