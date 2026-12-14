/**
 * FocusStudyAgent - AI Agent Telemetry & Policy Control Module
 */

class AgentManager {
  constructor() {
    this.api = window.apiClient;
    this.pollInterval = null;
  }

  async loadAgentStatus() {
    try {
      const data = await this.api.get('/agent/status');
      this.renderTelemetry(data);
      this.renderPermissions(data.permissions || {});
    } catch (err) {
      console.error('Failed to load agent status:', err);
      this.renderOfflineState();
    }
  }

  renderOfflineState() {
    const statusPill = document.getElementById('agent-status-badge');
    if (statusPill) {
      statusPill.textContent = 'OFFLINE';
      statusPill.className = 'badge badge-distracting';
    }
    const currentApp = document.getElementById('telemetry-current-app');
    if (currentApp) currentApp.textContent = 'Backend Offline';
  }

  renderTelemetry(data) {
    // Agent status
    const status = data.status || 'STOPPED';
    const badge = document.getElementById('agent-status-badge');
    if (badge) {
      badge.textContent = status;
      if (status === 'RUNNING') badge.className = 'badge badge-educational';
      else if (status === 'PAUSED') badge.className = 'badge';
      else badge.className = 'badge badge-distracting';
    }

    // Monitored App
    const currentApp = document.getElementById('telemetry-current-app');
    if (currentApp) currentApp.textContent = data.current_app_name || data.current_package || 'None (Idle)';

    // Active Restrictions
    const activeRestr = document.getElementById('telemetry-active-restrictions');
    if (activeRestr) activeRestr.textContent = data.active_restrictions_count ?? 0;

    // Last Action
    const lastAction = document.getElementById('telemetry-last-action');
    if (lastAction) {
      if (data.last_action) {
        const time = new Date(data.last_action.timestamp).toLocaleTimeString();
        lastAction.textContent = `${data.last_action.type} (${time})`;
      } else {
        lastAction.textContent = 'None';
      }
    }

    // Latest Decision Reason
    const decisionReason = document.getElementById('telemetry-latest-decision');
    if (decisionReason) {
      decisionReason.textContent = data.latest_decision_reason || 'Awaiting application usage events';
    }
  }

  renderPermissions(perms) {
    const usageEl = document.getElementById('perm-usage-access');
    const accessEl = document.getElementById('perm-accessibility');
    const overlayEl = document.getElementById('perm-overlay');

    if (usageEl) {
      usageEl.textContent = perms.usage_access ? 'GRANTED' : 'PENDING';
      usageEl.className = perms.usage_access ? 'badge badge-educational' : 'badge badge-distracting';
    }
    if (accessEl) {
      accessEl.textContent = perms.accessibility_service ? 'ACTIVE' : 'INACTIVE';
      accessEl.className = perms.accessibility_service ? 'badge badge-educational' : 'badge badge-distracting';
    }
    if (overlayEl) {
      overlayEl.textContent = perms.system_alert_window ? 'GRANTED' : 'PENDING';
      overlayEl.className = perms.system_alert_window ? 'badge badge-educational' : 'badge badge-distracting';
    }
  }

  async setAgentState(action) {
    try {
      const res = await this.api.post('/agent/control', { action });
      const newStatus = res?.new_status || (action === 'STOP' ? 'STOPPED' : action === 'PAUSE' ? 'PAUSED' : 'RUNNING');
      const badge = document.getElementById('agent-status-badge');
      if (badge) {
        badge.textContent = newStatus;
        badge.className = newStatus === 'RUNNING' ? 'badge badge-educational' : 'badge badge-distracting';
      }
      window.app.showToast(`Agent state set to: ${newStatus}`, 'info');
      await this.loadAgentStatus();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  async triggerEvaluation() {
    try {
      window.app.showToast('Evaluating policies...', 'info');
      const res = await this.api.post('/agent/evaluate', {});
      window.app.showToast(`Evaluation complete: ${res.action_taken || 'No action needed'}`, 'success');
      this.loadAgentStatus();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  startPolling(intervalMs = 5000) {
    if (this.pollInterval) clearInterval(this.pollInterval);
    this.pollInterval = setInterval(() => {
      // Only poll when agent view or dashboard is active and authenticated
      if (window.authManager.isAuthenticated()) {
        this.loadAgentStatus();
      }
    }, intervalMs);
  }

  stopPolling() {
    if (this.pollInterval) {
      clearInterval(this.pollInterval);
      this.pollInterval = null;
    }
  }
}

window.agentManager = new AgentManager();
