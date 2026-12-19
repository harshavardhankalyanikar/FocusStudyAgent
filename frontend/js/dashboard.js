/**
 * FocusStudyAgent - Main Dashboard Module
 */

class DashboardManager {
  constructor() {
    this.api = window.apiClient;
    this.chart = null;
    this.activeSessionTimer = null;
    this.activeSessionStartTime = null;
  }

  formatDuration(minutes) {
    if (minutes === null || minutes === undefined || isNaN(minutes)) return '0m';
    const hrs = Math.floor(minutes / 60);
    const mins = Math.round(minutes % 60);
    if (hrs > 0) {
      return `${hrs}h ${mins}m`;
    }
    return `${mins}m`;
  }

  async loadDashboardData() {
    const container = document.getElementById('dashboard-content');
    if (!container) return;

    try {
      this.setLoading(true);
      const data = await this.api.get('/dashboard');
      this.renderMetrics(data);
      this.renderActiveSession(data.active_session);
      this.renderDecisions(data.recent_decisions || []);
      this.renderChart(data.usage_breakdown || {});
      this.renderUpcomingSchedule(data.upcoming_schedule);
    } catch (err) {
      console.error('Failed to load dashboard:', err);
      window.app.showToast(err.message || 'Error loading dashboard metrics', 'error');
    } finally {
      this.setLoading(false);
    }
  }

  setLoading(isLoading) {
    const spinner = document.getElementById('dashboard-loader');
    const content = document.getElementById('dashboard-content');
    if (spinner && content) {
      spinner.style.display = isLoading ? 'block' : 'none';
      content.style.opacity = isLoading ? '0.5' : '1';
    }
  }

  renderMetrics(data) {
    // Total usage
    const totalUsageEl = document.getElementById('metric-total-usage');
    if (totalUsageEl) totalUsageEl.textContent = this.formatDuration(data.total_usage_today_minutes || 0);

    // Distracting usage
    const distractingUsageEl = document.getElementById('metric-distracting-usage');
    if (distractingUsageEl) distractingUsageEl.textContent = this.formatDuration(data.distracting_usage_today_minutes || 0);

    // Remaining limit
    const remainingLimitEl = document.getElementById('metric-remaining-limit');
    if (remainingLimitEl) {
      const remaining = data.remaining_limit_minutes;
      if (remaining === null || remaining === undefined) {
        remainingLimitEl.textContent = 'No Limit Set';
      } else if (remaining < 0) {
        remainingLimitEl.textContent = `Exceeded by ${Math.abs(remaining)}m`;
        remainingLimitEl.classList.add('highlight-danger');
      } else {
        remainingLimitEl.textContent = `${remaining}m left`;
        remainingLimitEl.classList.remove('highlight-danger');
      }
    }

    // Total study time
    const studyTimeEl = document.getElementById('metric-study-time');
    if (studyTimeEl) studyTimeEl.textContent = this.formatDuration(data.total_study_time_minutes || 0);

    // Number of interruptions
    const interruptionsEl = document.getElementById('metric-interruptions');
    if (interruptionsEl) interruptionsEl.textContent = data.interruption_count || 0;
  }

  renderActiveSession(session) {
    const card = document.getElementById('active-session-card');
    if (!card) return;

    if (!session || !session.is_active) {
      card.innerHTML = `
        <div class="session-info">
          <div class="session-badge" style="color: var(--text-muted);">
            <span>No Active Study Session</span>
          </div>
          <div class="session-subject">Start a focused session to lock distractions and track learning progress.</div>
        </div>
        <button class="btn btn-primary" onclick="window.dashboardManager.promptStartSession()">
          Start Study Session
        </button>
      `;
      if (this.activeSessionTimer) {
        clearInterval(this.activeSessionTimer);
        this.activeSessionTimer = null;
      }
      return;
    }

    this.activeSessionStartTime = new Date(session.start_time);
    card.innerHTML = `
      <div class="session-info">
        <div class="session-badge">
          <div class="pulse-dot"></div>
          <span>Active Study Session</span>
        </div>
        <div class="session-timer" id="session-live-timer">00:00:00</div>
        <div class="session-subject">Subject: <strong>${session.subject || 'General Focus'}</strong> ${session.resource_name ? `• ${session.resource_name}` : ''}</div>
      </div>
      <button class="btn btn-danger" onclick="window.dashboardManager.endSession('${session.session_id}')">
        End Study Session
      </button>
    `;

    this.startLiveTimer();
  }

  startLiveTimer() {
    if (this.activeSessionTimer) clearInterval(this.activeSessionTimer);
    const updateTimer = () => {
      const el = document.getElementById('session-live-timer');
      if (!el || !this.activeSessionStartTime) return;
      const now = new Date();
      const diffMs = Math.max(0, now - this.activeSessionStartTime);
      const totalSecs = Math.floor(diffMs / 1000);
      const hrs = String(Math.floor(totalSecs / 3600)).padStart(2, '0');
      const mins = String(Math.floor((totalSecs % 3600) / 60)).padStart(2, '0');
      const secs = String(totalSecs % 60).padStart(2, '0');
      el.textContent = `${hrs}:${mins}:${secs}`;
    };
    updateTimer();
    this.activeSessionTimer = setInterval(updateTimer, 1000);
  }

  async promptStartSession() {
    const subject = prompt('Enter Study Subject / Focus Topic:', 'Algorithms & System Design');
    if (!subject) return;

    try {
      await this.api.post('/study/sessions/start', { subject });
      window.app.showToast('Study session started! Distracting apps are restricted.', 'success');
      this.loadDashboardData();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  async endSession(sessionId) {
    if (!confirm('Are you sure you want to end this study session?')) return;
    try {
      await this.api.post('/study/sessions/end', { session_id: sessionId });
      window.app.showToast('Study session ended. Great work!', 'success');
      this.loadDashboardData();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  renderUpcomingSchedule(schedule) {
    const el = document.getElementById('upcoming-schedule-preview');
    if (!el) return;
    if (!schedule) {
      el.innerHTML = '<div class="empty-state">No scheduled study blocks for today.</div>';
      return;
    }
    el.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center;">
        <div>
          <div style="font-weight: 600; font-size: 1rem;">${schedule.subject}</div>
          <div style="color: var(--text-secondary); font-size: 0.85rem;">${schedule.start_time} - ${schedule.end_time}</div>
        </div>
        <span class="badge badge-educational">${schedule.break_interval_minutes ? `Break: ${schedule.break_interval_minutes}m` : 'Deep Work'}</span>
      </div>
    `;
  }

  renderDecisions(decisions) {
    const tbody = document.getElementById('recent-decisions-tbody');
    if (!tbody) return;

    if (!decisions || decisions.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="5" class="empty-state">No agent policy decisions recorded yet today.</td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = decisions.map(d => {
      let badgeClass = 'badge-unrestricted';
      if (d.action === 'INTERRUPT') badgeClass = 'badge-distracting';
      if (d.action === 'LAUNCH_STUDY' || d.action === 'ALLOW_STUDY') badgeClass = 'badge-educational';

      const time = new Date(d.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
      return `
        <tr>
          <td><span style="font-family: var(--font-mono); font-size: 0.8rem;">${time}</span></td>
          <td><strong>${d.application_name || d.package_name || 'System'}</strong></td>
          <td><span class="badge ${badgeClass}">${d.action}</span></td>
          <td style="color: var(--text-secondary); max-width: 320px;">${d.explanation || 'Evaluated against policy thresholds'}</td>
          <td>${d.executed ? '<span style="color: var(--success);">✓ Enforced</span>' : '<span style="color: var(--warning);">Pending</span>'}</td>
        </tr>
      `;
    }).join('');
  }

  renderChart(breakdown) {
    const canvas = document.getElementById('focus-distribution-chart');
    if (!canvas || typeof Chart === 'undefined') return;

    const distracting = breakdown.distracting_minutes || 0;
    const educational = breakdown.educational_minutes || 0;
    const unrestricted = breakdown.unrestricted_minutes || 0;

    if (this.chart) {
      this.chart.destroy();
    }

    const ctx = canvas.getContext('2d');
    this.chart = new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: ['Distracting Apps', 'Educational / Study', 'Unrestricted / Utilities'],
        datasets: [{
          data: [distracting, educational, unrestricted],
          backgroundColor: ['#ef4444', '#10b981', '#3b82f6'],
          borderWidth: 0,
          hoverOffset: 6
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'bottom',
            labels: { color: '#94a3b8', font: { family: 'inherit', size: 12 } }
          }
        },
        cutout: '70%'
      }
    });
  }
}

window.dashboardManager = new DashboardManager();
