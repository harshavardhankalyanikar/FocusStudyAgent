/**
 * FocusStudyAgent - Analytics, Reports & Looker BI Module
 */

class ReportsManager {
  constructor() {
    this.api = window.apiClient;
    this.appUsageChart = null;
    this.trendChart = null;
    this.lookmlFiles = [];
    this.lookmlLoaded = false;
  }

  async loadReports() {
    try {
      this.setLoading(true);
      const exploreSelect = document.getElementById('looker-explore-select');
      const activeExplore = exploreSelect ? exploreSelect.value : 'usage_records';

      const [daily, weekly] = await Promise.all([
        this.api.get('/reports/daily').catch(() => null),
        this.api.get('/reports/weekly').catch(() => null),
        this.loadLookerExplore(activeExplore).catch(() => null)
      ]);

      if (daily) this.renderDailyStats(daily);
      if (weekly) this.renderWeeklyTrends(weekly);
    } catch (err) {
      console.error('Failed to load reports:', err);
      window.app.showToast(err.message || 'Error generating reports', 'error');
    } finally {
      this.setLoading(false);
    }
  }

  setLoading(isLoading) {
    const spinner = document.getElementById('reports-loader');
    const content = document.getElementById('reports-content');
    if (spinner && content) {
      spinner.style.display = isLoading ? 'block' : 'none';
      content.style.opacity = isLoading ? '0.5' : '1';
    }
  }

  renderDailyStats(daily) {
    const goalPct = daily.goal_completion_percentage || 0;
    const goalEl = document.getElementById('report-goal-progress');
    const goalText = document.getElementById('report-goal-text');
    if (goalEl) goalEl.style.width = `${Math.min(100, goalPct)}%`;
    if (goalText) goalText.textContent = `${goalPct}% Goal Achieved`;

    const canvas = document.getElementById('app-usage-bar-chart');
    if (!canvas || typeof Chart === 'undefined') return;

    const apps = daily.applications_breakdown || [];
    const labels = apps.map(a => a.name || a.package_name);
    const dataVals = apps.map(a => a.usage_minutes || 0);
    const colors = apps.map(a => a.classification === 'DISTRACTING' ? '#ef4444' : a.classification === 'EDUCATIONAL' ? '#10b981' : '#3b82f6');

    if (this.appUsageChart) this.appUsageChart.destroy();

    const ctx = canvas.getContext('2d');
    this.appUsageChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels,
        datasets: [{
          label: 'Minutes Used Today',
          data: dataVals,
          backgroundColor: colors,
          borderRadius: 6
        }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: {
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: '#94a3b8' }
          },
          y: {
            grid: { display: false },
            ticks: { color: '#f8fafc', font: { weight: 'bold' } }
          }
        },
        plugins: {
          legend: { display: false }
        }
      }
    });
  }

  renderWeeklyTrends(weekly) {
    const canvas = document.getElementById('weekly-trends-line-chart');
    if (!canvas || typeof Chart === 'undefined') return;

    const days = weekly.days || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const studyHours = weekly.study_hours || [0, 0, 0, 0, 0, 0, 0];
    const distractingHours = weekly.distracting_hours || [0, 0, 0, 0, 0, 0, 0];

    if (this.trendChart) this.trendChart.destroy();

    const ctx = canvas.getContext('2d');
    this.trendChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: days,
        datasets: [
          {
            label: 'Study Hours',
            data: studyHours,
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.1)',
            fill: true,
            tension: 0.35
          },
          {
            label: 'Distracting Hours',
            data: distractingHours,
            borderColor: '#ef4444',
            backgroundColor: 'rgba(239, 68, 68, 0.1)',
            fill: true,
            tension: 0.35
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: {
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: '#94a3b8' }
          },
          y: {
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: '#94a3b8' }
          }
        },
        plugins: {
          legend: {
            position: 'top',
            labels: { color: '#94a3b8' }
          }
        }
      }
    });
  }

  async loadLookerExplore(exploreName = 'usage_records') {
    const summary = await this.api.get(`/reports/looker/summary?explore=${encodeURIComponent(exploreName)}&days=30`);
    if (!summary) return;

    const kpi = summary.kpi_summary || {};
    const setKpi = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    setKpi('looker-kpi-study', `${kpi.total_study_minutes ?? 0}m`);
    setKpi('looker-kpi-distracting', `${kpi.total_distracting_minutes ?? 0}m`);
    setKpi('looker-kpi-ratio', `${kpi.focus_ratio_pct ?? 0}%`);
    setKpi('looker-kpi-interventions', `${kpi.total_interventions ?? 0}`);

    this.renderLookerExploreTable(summary.fields || [], summary.rows || []);
    this.applyLookerEmbedConfig(summary.embed_config || {});
  }

  renderLookerExploreTable(fields, rows) {
    const thead = document.getElementById('looker-explore-thead');
    const tbody = document.getElementById('looker-explore-tbody');
    if (!thead || !tbody) return;

    thead.replaceChildren();
    tbody.replaceChildren();

    if (fields.length === 0) return;

    const headerRow = document.createElement('tr');
    fields.forEach(field => {
      const th = document.createElement('th');
      th.textContent = field.label || field.name;
      headerRow.appendChild(th);
    });
    thead.appendChild(headerRow);

    if (rows.length === 0) {
      const emptyTr = document.createElement('tr');
      const emptyTd = document.createElement('td');
      emptyTd.colSpan = fields.length;
      emptyTd.style.textAlign = 'center';
      emptyTd.style.color = 'var(--text-muted)';
      emptyTd.textContent = 'No records captured yet in this LookML explore.';
      emptyTr.appendChild(emptyTd);
      tbody.appendChild(emptyTr);
      return;
    }

    rows.slice(0, 25).forEach(row => {
      const tr = document.createElement('tr');
      fields.forEach(field => {
        const td = document.createElement('td');
        const val = row[field.name];
        td.textContent = val !== null && val !== undefined ? String(val) : '-';
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  applyLookerEmbedConfig(cfg) {
    const instInput = document.getElementById('looker-instance-url');
    const embedInput = document.getElementById('looker-embed-url');
    const frameWrap = document.getElementById('looker-embed-frame-wrapper');
    const iframe = document.getElementById('looker-embed-iframe');

    if (instInput && document.activeElement !== instInput) {
      instInput.value = cfg.instance_url || '';
    }
    if (embedInput && document.activeElement !== embedInput) {
      embedInput.value = cfg.embed_url || '';
    }
    if (frameWrap && iframe) {
      if (cfg.embed_url) {
        iframe.src = cfg.embed_url;
        frameWrap.style.display = 'block';
      } else {
        iframe.removeAttribute('src');
        frameWrap.style.display = 'none';
      }
    }
  }

  async toggleLookMLPanel() {
    const panel = document.getElementById('looker-lookml-panel');
    if (!panel) return;
    const isHidden = panel.style.display === 'none' || !panel.style.display;
    panel.style.display = isHidden ? 'block' : 'none';

    if (isHidden && !this.lookmlLoaded) {
      try {
        const project = await this.api.get('/reports/looker/lookml');
        this.lookmlFiles = project.files || [];
        this.lookmlLoaded = true;

        const countEl = document.getElementById('looker-lookml-count');
        if (countEl) countEl.textContent = String(this.lookmlFiles.length);

        const selectEl = document.getElementById('looker-lookml-file-select');
        if (selectEl) {
          selectEl.replaceChildren();
          this.lookmlFiles.forEach((f, idx) => {
            const opt = document.createElement('option');
            opt.value = String(idx);
            opt.textContent = f.path;
            selectEl.appendChild(opt);
          });
        }
        this.renderSelectedLookMLFile();
      } catch (err) {
        window.app.showToast(err.message || 'Could not load LookML project files', 'error');
      }
    }
  }

  renderSelectedLookMLFile() {
    const selectEl = document.getElementById('looker-lookml-file-select');
    const codeEl = document.getElementById('looker-lookml-code');
    if (!selectEl || !codeEl) return;
    const idx = parseInt(selectEl.value || '0', 10);
    const file = this.lookmlFiles[idx];
    codeEl.textContent = file ? file.content : '';
  }

  async downloadLookerExport(format = 'csv') {
    const exploreSelect = document.getElementById('looker-explore-select');
    const explore = exploreSelect ? exploreSelect.value : 'usage_records';
    const token = this.api.getToken();

    try {
      const response = await fetch(
        `/api/reports/looker/export?explore=${encodeURIComponent(explore)}&format=${encodeURIComponent(format)}&days=30`,
        {
          method: 'GET',
          headers: token ? { 'Authorization': `Bearer ${token}` } : {}
        }
      );
      if (!response.ok) {
        const errText = await response.text();
        throw new Error(errText || `Export failed with status ${response.status}`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `focus_study_agent_${explore}.${format}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);

      window.app.showToast(`Exported Looker ${format.toUpperCase()} dataset`, 'success');
    } catch (err) {
      window.app.showToast(err.message || 'Export failed', 'error');
    }
  }

  async saveLookerConfig(event) {
    event.preventDefault();
    const instInput = document.getElementById('looker-instance-url');
    const embedInput = document.getElementById('looker-embed-url');

    try {
      const updated = await this.api.put('/reports/looker/config', {
        instance_url: instInput ? instInput.value.trim() || null : null,
        embed_url: embedInput ? embedInput.value.trim() || null : null
      });
      this.applyLookerEmbedConfig(updated);
      window.app.showToast('Looker configuration updated', 'success');
    } catch (err) {
      window.app.showToast(err.message || 'Invalid Looker URL', 'error');
    }
  }
}

window.reportsManager = new ReportsManager();
