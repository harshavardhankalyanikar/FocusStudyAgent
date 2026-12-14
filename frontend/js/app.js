/**
 * FocusStudyAgent - Main Application Orchestrator
 */

class Application {
  constructor() {
    this.currentView = 'dashboard';
    this.heartbeatTimer = null;
    this.pairingInterval = null;
  }

  init() {
    this.bindEvents();
    this.handleRoute();
    this.checkAuthUI();
    this.startHeartbeat();
    
    // Register listeners
    window.addEventListener('hashchange', () => this.handleRoute());
    window.addEventListener('auth:unauthorized', () => {
      this.showToast('Session expired. Please log in.', 'warning');
      this.openModal('modal-auth');
      this.checkAuthUI();
    });
    window.addEventListener('auth:login_success', (e) => {
      this.showToast(`Welcome back, ${e.detail.user?.username || 'Owner'}!`, 'success');
      this.closeModal('modal-auth');
      this.checkAuthUI();
      this.refreshCurrentView();
    });
    window.addEventListener('auth:logged_out', () => {
      this.showToast('Logged out successfully.', 'info');
      this.checkAuthUI();
      this.openModal('modal-auth');
    });

    // Check if initial login required
    if (!window.authManager.isAuthenticated()) {
      this.openModal('modal-auth');
    } else {
      this.refreshCurrentView();
    }
  }

  bindEvents() {
    // Navigation links
    document.querySelectorAll('.nav-link[data-view]').forEach(link => {
      link.addEventListener('click', (e) => {
        e.preventDefault();
        const view = link.dataset.view;
        window.location.hash = view;
      });
    });

    // Mobile sidebar toggle
    const mobileMenuBtn = document.getElementById('mobile-menu-toggle');
    if (mobileMenuBtn) {
      mobileMenuBtn.addEventListener('click', () => {
        document.querySelector('.sidebar').classList.toggle('mobile-open');
      });
    }

    // Modal background click to close
    document.querySelectorAll('.modal-backdrop').forEach(modal => {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) {
          modal.classList.remove('active');
        }
      });
    });
  }

  handleRoute() {
    const hash = window.location.hash.replace('#', '') || 'dashboard';
    this.switchView(hash);
  }

  switchView(viewName) {
    const validViews = ['dashboard', 'applications', 'resources', 'schedule', 'agent', 'reports', 'settings'];
    const target = validViews.includes(viewName) ? viewName : 'dashboard';
    this.currentView = target;

    // Update nav links
    document.querySelectorAll('.nav-link').forEach(link => {
      link.classList.toggle('active', link.dataset.view === target);
    });

    // Update panels
    document.querySelectorAll('.view-panel').forEach(panel => {
      panel.classList.toggle('active', panel.id === `view-${target}`);
    });

    // Update page title
    const titleMap = {
      dashboard: 'Productivity Overview',
      applications: 'Monitored Applications',
      resources: 'Study Resources & Courses',
      schedule: 'Focus & Study Schedules',
      agent: 'AI Productivity Agent',
      reports: 'Analytics & Usage Reports',
      settings: 'Device Pairing & Security'
    };
    const titleEl = document.getElementById('page-title');
    if (titleEl) titleEl.textContent = titleMap[target] || 'Productivity Overview';

    // Close mobile menu if open
    document.querySelector('.sidebar')?.classList.remove('mobile-open');

    // Load view data
    if (window.authManager.isAuthenticated()) {
      this.refreshCurrentView();
    }
  }

  refreshCurrentView() {
    switch (this.currentView) {
      case 'dashboard':
        window.dashboardManager.loadDashboardData();
        break;
      case 'applications':
        window.applicationsManager.loadApplications();
        break;
      case 'resources':
        window.resourcesManager.loadResources();
        break;
      case 'schedule':
        window.scheduleManager.loadSchedules();
        break;
      case 'agent':
        window.agentManager.loadAgentStatus();
        break;
      case 'reports':
        window.reportsManager.loadReports();
        break;
      case 'settings':
        this.loadSettings();
        break;
    }
  }

  checkAuthUI() {
    const user = window.authManager.getCurrentUser();
    const userBadge = document.getElementById('sidebar-user-badge');
    const userName = document.getElementById('user-display-name');
    const userRole = document.getElementById('user-display-role');

    if (user && window.authManager.isAuthenticated()) {
      if (userBadge) userBadge.style.display = 'flex';
      if (userName) userName.textContent = user.username || 'Owner';
      if (userRole) userRole.textContent = user.role || 'OWNER';
    } else {
      if (userBadge) userBadge.style.display = 'none';
    }
  }

  // Modals
  openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.add('active');
  }

  closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove('active');
  }

  // Toasts
  showToast(message, type = 'info', durationMs = 3500) {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
      <span>${type === 'success' ? '✓' : type === 'error' ? '✕' : 'ℹ'}</span>
      <div>${message}</div>
    `;

    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(100%)';
      toast.style.transition = 'all 0.3s ease-in-out';
      setTimeout(() => toast.remove(), 300);
    }, durationMs);
  }

  // Heartbeat & Connection Health
  startHeartbeat(intervalMs = 12000) {
    const checkHealth = async () => {
      const indicator = document.getElementById('connection-status-dot');
      const text = document.getElementById('connection-status-text');
      try {
        const res = await window.apiClient.get('/health', { timeoutMs: 3000 });
        if (indicator) indicator.className = 'status-indicator online';
        if (text) text.textContent = 'Agent Connected';
      } catch {
        if (indicator) indicator.className = 'status-indicator offline';
        if (text) text.textContent = 'Backend Offline';
      }
    };

    checkHealth();
    this.heartbeatTimer = setInterval(checkHealth, intervalMs);
  }

  // Device Pairing
  async initiateDevicePairing() {
    const display = document.getElementById('pairing-code-box');
    const countdown = document.getElementById('pairing-code-countdown');
    if (!display) return;

    try {
      display.textContent = '...';
      const data = await window.authManager.generatePairingCode();
      const code = data.pairing_code;
      display.textContent = code;

      let remainingSecs = Math.max(0, Math.floor((new Date(data.expires_at) - new Date()) / 1000)) || 300;
      if (this.pairingInterval) clearInterval(this.pairingInterval);

      this.pairingInterval = setInterval(() => {
        remainingSecs--;
        if (remainingSecs <= 0) {
          clearInterval(this.pairingInterval);
          display.textContent = 'EXPIRED';
          if (countdown) countdown.textContent = 'Code expired. Generate a new code to pair.';
        } else {
          const m = Math.floor(remainingSecs / 60);
          const s = String(remainingSecs % 60).padStart(2, '0');
          if (countdown) countdown.textContent = `Expires in ${m}:${s}. Enter this on your Android device.`;
        }
      }, 1000);
    } catch (err) {
      window.app.showToast(err.message, 'error');
      display.textContent = 'ERROR';
    }
  }

  async loadSettings() {
    try {
      const devices = await window.authManager.listDevices();
      const activeDevices = (devices || []).filter(d => d.is_active !== false);
      const listEl = document.getElementById('settings-devices-list');
      if (!listEl) return;

      if (activeDevices.length === 0) {
        listEl.innerHTML = '<div class="empty-state">No Android devices paired yet. Click Pair New Device above.</div>';
        return;
      }

      listEl.innerHTML = activeDevices.map(d => `
        <div data-device-id="${d.id}" style="display: flex; align-items: center; justify-content: space-between; padding: 0.85rem; background: var(--bg-input); border-radius: var(--radius-md); border: 1px solid var(--border-color); margin-bottom: 0.5rem;">
          <div>
            <div style="font-weight: 600;">${d.device_name || 'Android Device'} <span class="badge badge-educational" style="margin-left: 0.4rem;">ACTIVE</span></div>
            <div style="font-size: 0.75rem; color: var(--text-muted); font-family: var(--font-mono);">${d.id} • Last seen ${new Date(d.last_seen_at || d.created_at).toLocaleString()}</div>
          </div>
          <button type="button" class="btn btn-danger btn-sm" onclick="window.app.revokeDeviceAction('${d.id}')">Revoke</button>
        </div>
      `).join('');
    } catch (err) {
      console.warn('Could not load devices:', err);
    }
  }

  async revokeDeviceAction(deviceId) {
    try {
      await window.authManager.revokeDevice(deviceId);
      this.showToast('Device revoked successfully', 'success');
      await this.loadSettings();
    } catch (err) {
      this.showToast(err.message, 'error');
    }
  }
}

// Global Bootstrap
document.addEventListener('DOMContentLoaded', () => {
  window.app = new Application();
  window.app.init();
});
