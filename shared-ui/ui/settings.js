  function setSettingsOpen(open) {
    const overlay = document.querySelector('[data-settings-overlay]');
    if (!overlay) return;
    overlay.classList.toggle('open', Boolean(open));
    overlay.setAttribute('aria-hidden', String(!open));
  }

  async function refreshSettings() {
    if (window.location.protocol === 'file:') {
      renderAppearanceSettings({ theme_id: localStorage.getItem('helm.themeId') || 'helm-default' });
      return;
    }
    const settings = await apiFetch('/api/settings');
    renderAppearanceSettings(settings);
  }

  async function updateTheme(themeId) {
    applyTheme(themeId);
    if (window.location.protocol === 'file:') return;
    const settings = await apiFetch('/api/settings', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ theme_id: currentThemeId })
    });
    renderAppearanceSettings(settings);
  }

  function currentApiMode() {
    return UI_MODE_TO_API[normalizeMode(currentUiMode)] || 'sideproject';
  }

  function formatBytes(size) {
    if (typeof size !== 'number') return '';
    return size < 1024 ? `${size} B` : `${(size / 1024).toFixed(1)} KB`;
  }

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>'"]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[char]));
  }

