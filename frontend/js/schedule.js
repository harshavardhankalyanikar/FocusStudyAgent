/**
 * FocusStudyAgent - Study Schedule Manager Module
 */

class ScheduleManager {
  constructor() {
    this.api = window.apiClient;
    this.schedules = [];
  }

  async loadSchedules() {
    try {
      this.setLoading(true);
      const data = await this.api.get('/study/schedules');
      this.schedules = data.items || data || [];
      this.renderTable();
    } catch (err) {
      console.error('Failed to load schedules:', err);
      window.app.showToast(err.message || 'Error loading schedules', 'error');
    } finally {
      this.setLoading(false);
    }
  }

  setLoading(isLoading) {
    const spinner = document.getElementById('schedules-loader');
    const container = document.getElementById('schedules-table-container');
    if (spinner && container) {
      spinner.style.display = isLoading ? 'block' : 'none';
      container.style.opacity = isLoading ? '0.5' : '1';
    }
  }

  renderTable() {
    const tbody = document.getElementById('schedules-tbody');
    if (!tbody) return;

    if (this.schedules.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="6" class="empty-state">
            <div class="empty-state-icon">⏰</div>
            <div>No study schedules defined.</div>
            <div style="font-size: 0.85rem; color: var(--text-muted); margin-top: 0.25rem;">
              Set routine study blocks to automatically lock distracting apps during focus hours.
            </div>
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = this.schedules.map(sch => {
      const days = sch.days_of_week && sch.days_of_week.length > 0 ? sch.days_of_week.join(', ') : 'Daily';
      return `
        <tr>
          <td><strong>${sch.subject || 'Focus Period'}</strong></td>
          <td><span style="font-family: var(--font-mono); font-weight: 600;">${sch.start_time} - ${sch.end_time}</span></td>
          <td><span style="color: var(--text-secondary); font-size: 0.85rem;">${days}</span></td>
          <td>${sch.break_interval_minutes ? `${sch.break_interval_minutes}m break` : 'Continuous'}</td>
          <td>
            <label class="switch">
              <input type="checkbox" ${sch.is_active ? 'checked' : ''} 
                     onchange="window.scheduleManager.toggleActive('${sch.id}', this.checked)">
              <span class="slider"></span>
            </label>
          </td>
          <td>
            <button class="btn btn-danger btn-sm" onclick="window.scheduleManager.deleteSchedule('${sch.id}')">Delete</button>
          </td>
        </tr>
      `;
    }).join('');
  }

  async addSchedule(event) {
    if (event) event.preventDefault();
    const subject = document.getElementById('sch-subject').value.trim();
    const startTime = document.getElementById('sch-start-time').value;
    const endTime = document.getElementById('sch-end-time').value;
    const breakInterval = parseInt(document.getElementById('sch-break-interval').value, 10);
    
    // Read checked days
    const checkedDays = Array.from(document.querySelectorAll('input[name="sch-day"]:checked')).map(el => el.value);

    if (!subject || !startTime || !endTime) {
      window.app.showToast('Subject, start time, and end time are required.', 'warning');
      return;
    }

    if (startTime >= endTime) {
      window.app.showToast('Start time must be strictly before end time.', 'error');
      return;
    }

    try {
      await this.api.post('/study/schedules', {
        subject,
        start_time: startTime,
        end_time: endTime,
        break_interval_minutes: isNaN(breakInterval) ? 0 : breakInterval,
        days_of_week: checkedDays.length > 0 ? checkedDays : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'],
        is_active: true
      });
      window.app.showToast('Study schedule added', 'success');
      window.app.closeModal('modal-add-schedule');
      document.getElementById('form-add-schedule').reset();
      this.loadSchedules();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  async toggleActive(id, isActive) {
    try {
      await this.api.put(`/study/schedules/${id}`, { is_active: isActive });
      window.app.showToast(`Schedule ${isActive ? 'activated' : 'paused'}`, 'info');
      this.loadSchedules();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  async deleteSchedule(id) {
    if (!confirm('Are you sure you want to delete this schedule?')) return;
    try {
      await this.api.delete(`/study/schedules/${id}`);
      window.app.showToast('Schedule deleted', 'success');
      this.loadSchedules();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }
}

window.scheduleManager = new ScheduleManager();
