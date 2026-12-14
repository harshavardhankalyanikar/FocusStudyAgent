/**
 * FocusStudyAgent - Study Resource Manager Module
 */

class ResourcesManager {
  constructor() {
    this.api = window.apiClient;
    this.resources = [];
  }

  async loadResources() {
    try {
      this.setLoading(true);
      const data = await this.api.get('/study/resources');
      this.resources = data.items || data || [];
      this.renderGrid();
    } catch (err) {
      console.error('Failed to load study resources:', err);
      window.app.showToast(err.message || 'Error loading study resources', 'error');
    } finally {
      this.setLoading(false);
    }
  }

  setLoading(isLoading) {
    const spinner = document.getElementById('resources-loader');
    const grid = document.getElementById('resources-grid-container');
    if (spinner && grid) {
      spinner.style.display = isLoading ? 'block' : 'none';
      grid.style.opacity = isLoading ? '0.5' : '1';
    }
  }

  renderGrid() {
    const container = document.getElementById('resources-grid-container');
    if (!container) return;

    if (this.resources.length === 0) {
      container.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <div class="empty-state-icon">📚</div>
          <div>No educational resources configured yet.</div>
          <div style="font-size: 0.85rem; color: var(--text-muted); margin-top: 0.35rem;">
            Add YouTube playlists, LeetCode problems, NxtWave, Coursera, or custom learning sites to redirect during interruptions.
          </div>
        </div>
      `;
      return;
    }

    container.innerHTML = this.resources.map(res => {
      const stars = '★'.repeat(Math.min(5, Math.max(1, res.priority || 1))) + '☆'.repeat(Math.max(0, 5 - (res.priority || 1)));
      return `
        <div class="resource-card">
          <div>
            <div class="resource-header">
              <span class="resource-platform-badge">${res.category || 'Website'}</span>
              <div class="priority-indicator" title="Priority ${res.priority} of 5">${stars}</div>
            </div>
            <div class="resource-name">${res.name}</div>
            <div class="resource-meta" style="margin-top: 0.25rem;">
              <span>Subject: <strong>${res.subject || 'General'}</strong></span>
            </div>
            <div style="margin-top: 0.5rem; word-break: break-all; font-size: 0.75rem; color: var(--text-muted);">
              ${res.url}
            </div>
          </div>

          <div class="resource-actions">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
              <label class="switch">
                <input type="checkbox" ${res.is_enabled ? 'checked' : ''} 
                       onchange="window.resourcesManager.toggleEnabled('${res.id}', this.checked)">
                <span class="slider"></span>
              </label>
              <span style="font-size: 0.75rem; color: var(--text-muted);">${res.is_enabled ? 'Active' : 'Disabled'}</span>
            </div>
            <div style="display: flex; gap: 0.4rem;">
              <a href="${res.url}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">Launch ↗</a>
              <button class="btn btn-danger btn-sm" onclick="window.resourcesManager.deleteResource('${res.id}')">Delete</button>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  async addResource(event) {
    if (event) event.preventDefault();
    const name = document.getElementById('res-name').value.trim();
    const url = document.getElementById('res-url').value.trim();
    const category = document.getElementById('res-category').value;
    const subject = document.getElementById('res-subject').value.trim();
    const priority = parseInt(document.getElementById('res-priority').value, 10);

    if (!name || !url || !subject) {
      window.app.showToast('Please fill out all required fields.', 'warning');
      return;
    }

    try {
      new URL(url);
    } catch {
      window.app.showToast('Please provide a valid URL including http:// or https://', 'error');
      return;
    }

    try {
      await this.api.post('/study/resources', {
        name,
        url,
        category,
        subject,
        priority: isNaN(priority) ? 3 : priority,
        is_enabled: true
      });
      window.app.showToast('Study resource added successfully', 'success');
      window.app.closeModal('modal-add-resource');
      document.getElementById('form-add-resource').reset();
      this.loadResources();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  async toggleEnabled(id, isEnabled) {
    try {
      await this.api.put(`/study/resources/${id}`, { is_enabled: isEnabled });
      window.app.showToast(`Resource ${isEnabled ? 'enabled' : 'disabled'}`, 'info');
      this.loadResources();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }

  async deleteResource(id) {
    if (!confirm('Are you sure you want to remove this learning resource?')) return;
    try {
      await this.api.delete(`/study/resources/${id}`);
      window.app.showToast('Resource removed', 'success');
      this.loadResources();
    } catch (err) {
      window.app.showToast(err.message, 'error');
    }
  }
}

window.resourcesManager = new ResourcesManager();
