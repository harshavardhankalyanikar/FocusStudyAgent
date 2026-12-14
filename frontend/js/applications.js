/**
 * FocusStudyAgent - Application Management Module
 */

class ApplicationsManager {
  constructor() {
    this.api = window.apiClient;
    this.applications = [];
    this.currentFilter = 'ALL';
  }

  async loadApplications() {
    try {
      this.setLoading(true);
      const data = await this.api.get('/applications');
      this.applications = data.items || data || [];
      this.renderTable();
    } catch (err) {
      console.error('Failed to load applications:', err);
      window.app.showToast(err.message || 'Error loading application catalog', 'error');
    } finally {
      this.setLoading(false);
    }
  }

  setLoading(isLoading) {
    const spinner = document.getElementById('apps-loader');
    const table = document.getElementById('apps-table-container');
    if (spinner && table) {
      spinner.style.display = isLoading ? 'block' : 'none';
      table.style.opacity = isLoading ? '0.5' : '1';
    }
  }

  setFilter(filter) {
    this.currentFilter = filter;
    document.querySelectorAll('.app-filter-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.filter === filter);
    });
    this.renderTable();
  }

  renderTable() {
    const tbody = document.getElementById('applications-tbody');
    if (!tbody) return;

    let filtered = this.applications;
    if (this.currentFilter !== 'ALL') {
      filtered = this.applications.filter(a => a.classification === this.currentFilter);
    }

    if (filtered.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="6" class="empty-state">
            <div class="empty-state-icon">📱</div>
            <div>No applications found matching the selected filter.</div>
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = filtered.map(app => {
      let badgeClass = 'badge-unrestricted';
      if (app.classification === 'DISTRACTING') badgeClass = 'badge-distracting';
      if (app.classification === 'EDUCATIONAL') badgeClass = 'badge-educational';

      const usageMins = app.usage_today_minutes || 0;
      const limitMins = app.daily_limit_minutes || 0;
      const pct = limitMins > 0 ? Math.min(100, Math.round((usageMins / limitMins) * 100)) : 0;
      const isOver = limitMins > 0 && usageMins >= limitMins;

      return `
        <tr>
          <td>
            <div style="display: flex; align-items: center; gap: 0.75rem;">
              <div class="brand-icon" style="width: 32px; height: 32px; font-size: 0.85rem; border-radius: var(--radius-sm);">
                ${(app.name || app.package_name).charAt(0).toUpperCase()}
              </div>
              <div>
                <div style="font-weight: 600;">${app.name || app.package_name}</div>
                <div style="font-size: 0.75rem; color: var(--text-muted); font-family: var(--font-mono);">${app.package_name}</div>
              </div>
            </div>
          </td>
          <td>
            <select class="form-control" style="padding: 0.3rem 0.5rem; font-size: 0.8rem; width: auto;" 
                    onchange="window.applicationsManager.updateClassification('${app.package_name}', this.value)">
              <option value="DISTRACTING" ${app.classification === 'DISTRACTING' ? 'selected' : ''}>Distracting</option>
              <option value="EDUCATIONAL" ${app.classification === 'EDUCATIONAL' ? 'selected' : ''}>Educational</option>
              <option value="UNRESTRICTED" ${app.classification === 'UNRESTRICTED' ? 'selected' : ''}>Unrestricted</option>
            </select>
          </td>
          <td>
            <div style="display: flex; align-items: center; gap: 0.5rem;">
              <span style="font-weight: 600;">${limitMins > 0 ? `${limitMins}m` : 'None'}</span>
              <button class="btn btn-outline btn-sm" onclick="window.applicationsManager.promptLimit('${app.package_name}', ${limitMins})">Edit</button>
            </div>
          </td>
          <td>
            <div>
              <div style="display: flex; justify-content: space-between; font-size: 0.8rem; margin-bottom: 0.2rem;">
                <span style="${isOver ? 'color: var(--danger); font-weight: 700;' : ''}">${usageMins}m used</span>
                ${limitMins > 0 ? `<span style="color: var(--text-muted);">${pct}%</span>` : ''}
              </div>
              ${limitMins > 0 ? `
                <div style="width: 100%; height: 6px; background-color: var(--bg-input); border-radius: 3px; overflow: hidden;">
                  <div style="width: ${pct}%; height: 100%; background-color: ${isOver ? 'var(--danger)' : 'var(--primary)'};"></div>
                </div>
              ` : ''}
            </div>
          </td>
          <td>
            <label class="switch">
              <input type="checkbox" ${app.is_monitored ? 'checked' : ''} 
                     onchange="window.applicationsManager.toggleMonitoring('${app.package_name}', this.checked)">
              <span class="slider"></span>
            </label>
          </td>
        </tr>
      `;
    }).join('');
  }

  async updateClassification(packageName, newClassification) {
    try {
      await this.api.put(`/applications/${encodeURIComponent(packageName)}`, { classification: newClassification });
      window.app.showToast('Application classification updated', 'success');
      await this.loadApplications();
    } catch (err) {
      window.app.showToast(err.message, 'error');
      await this.loadApplications();
    }
  }

  async promptLimit(packageName, currentLimit) {
    const input = prompt('Enter daily usage limit in minutes (0 for no limit):', currentLimit || 60);
    if (input === null) return;
    const limit = parseInt(input, 10);
    if (isNaN(limit) || limit < 0) {
      window.app.showToast('Please enter a valid positive integer.', 'warning');
      return;
    }
    try {
      await this.api.put(`/applications/${encodeURIComponent(packageName)}`, { daily_limit_minutes: limit });
      window.app.showToast(`Daily limit set to ${limit} minutes`, 'success');
      await this.loadApplications();
    } catch (err) {
      window.app.showToast(err.message, 'error');
      await this.loadApplications();
    }
  }

  async toggleMonitoring(packageName, isMonitored) {
    try {
      await this.api.put(`/applications/${encodeURIComponent(packageName)}`, { is_monitored: isMonitored });
      window.app.showToast(`Monitoring ${isMonitored ? 'enabled' : 'disabled'}`, 'info');
      await this.loadApplications();
    } catch (err) {
      window.app.showToast(err.message, 'error');
      await this.loadApplications();
    }
  }
}

window.applicationsManager = new ApplicationsManager();
