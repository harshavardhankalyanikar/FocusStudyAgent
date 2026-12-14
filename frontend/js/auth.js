/**
 * FocusStudyAgent - Authentication & Session Management Module
 */

class AuthManager {
  constructor() {
    this.api = window.apiClient;
    this.pairingTimer = null;
  }

  isAuthenticated() {
    return !!this.api.getToken();
  }

  getCurrentUser() {
    return this.api.getUser();
  }

  async login(username, password) {
    if (!username || !password) {
      throw new Error('Username and password are required.');
    }
    const response = await this.api.post('/auth/login', { username, password });
    if (response && response.access_token) {
      this.api.setToken(response.access_token);
      this.api.setUser(response.user || { username, role: response.role || 'OWNER' });
      window.dispatchEvent(new CustomEvent('auth:login_success', { detail: response }));
      return response;
    }
    throw new Error('Invalid authentication response from server.');
  }

  async register(username, email, password) {
    if (!username || !email || !password) {
      throw new Error('All registration fields are required.');
    }
    if (password.length < 8) {
      throw new Error('Password must be at least 8 characters long.');
    }
    const response = await this.api.post('/auth/register', { username, email, password });
    return response;
  }

  async logout() {
    try {
      if (this.isAuthenticated()) {
        await this.api.post('/auth/logout', {});
      }
    } catch (err) {
      console.warn('Logout API call failed:', err);
    } finally {
      this.api.clearAuth();
      window.dispatchEvent(new CustomEvent('auth:logged_out'));
    }
  }

  async changePassword(oldPassword, newPassword) {
    if (!oldPassword || !newPassword) {
      throw new Error('Both current and new passwords are required.');
    }
    if (newPassword.length < 8) {
      throw new Error('New password must be at least 8 characters long.');
    }
    return await this.api.post('/auth/change-password', {
      old_password: oldPassword,
      new_password: newPassword
    });
  }

  async generatePairingCode() {
    const response = await this.api.post('/devices/pair', {});
    return response; // Expected { pairing_code, expires_at, qr_payload }
  }

  async listDevices() {
    return await this.api.get('/devices');
  }

  async revokeDevice(deviceId) {
    return await this.api.delete(`/devices/${deviceId}`);
  }
}

window.authManager = new AuthManager();
