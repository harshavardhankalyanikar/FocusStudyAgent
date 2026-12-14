/**
 * FocusStudyAgent - Unified API Client
 * Manages same-origin communication with Express gateway and intercepts auth states.
 */

class ApiClient {
  constructor(baseUrl = '/api', defaultTimeoutMs = 10000) {
    this.baseUrl = baseUrl;
    this.defaultTimeoutMs = defaultTimeoutMs;
  }

  getToken() {
    return localStorage.getItem('focus_access_token');
  }

  setToken(token) {
    if (token) {
      localStorage.setItem('focus_access_token', token);
    } else {
      localStorage.removeItem('focus_access_token');
    }
  }

  clearAuth() {
    localStorage.removeItem('focus_access_token');
    localStorage.removeItem('focus_user');
  }

  getUser() {
    try {
      const u = localStorage.getItem('focus_user');
      return u ? JSON.parse(u) : null;
    } catch {
      return null;
    }
  }

  setUser(user) {
    if (user) {
      localStorage.setItem('focus_user', JSON.stringify(user));
    } else {
      localStorage.removeItem('focus_user');
    }
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
    const token = this.getToken();

    const headers = {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
      ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
      ...(options.headers || {})
    };

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), options.timeoutMs || this.defaultTimeoutMs);

    const config = {
      method: options.method || 'GET',
      headers,
      signal: controller.signal,
      ...(options.body ? { body: typeof options.body === 'string' ? options.body : JSON.stringify(options.body) } : {})
    };

    try {
      const response = await fetch(url, config);
      clearTimeout(timeout);

      // Handle 401 Session Expiration
      if (response.status === 401) {
        this.clearAuth();
        window.dispatchEvent(new CustomEvent('auth:unauthorized', { detail: { endpoint } }));
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || errorData.message || 'Session expired. Please log in again.');
      }

      const contentType = response.headers.get('content-type') || '';
      let data = null;
      if (contentType.includes('application/json')) {
        data = await response.json();
      } else {
        data = await response.text();
      }

      if (!response.ok) {
        const errorMsg = data && (data.detail || data.message || data.error) ? (data.detail || data.message || data.error) : `Request failed with status ${response.status}`;
        const error = new Error(errorMsg);
        error.status = response.status;
        error.data = data;
        throw error;
      }

      return data;
    } catch (err) {
      clearTimeout(timeout);
      if (err.name === 'AbortError') {
        throw new Error(`Request timed out after ${options.timeoutMs || this.defaultTimeoutMs}ms`);
      }
      throw err;
    }
  }

  get(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'GET' });
  }

  post(endpoint, body, options = {}) {
    return this.request(endpoint, { ...options, method: 'POST', body });
  }

  put(endpoint, body, options = {}) {
    return this.request(endpoint, { ...options, method: 'PUT', body });
  }

  delete(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'DELETE' });
  }
}

// Global Singleton Export
window.apiClient = new ApiClient();
