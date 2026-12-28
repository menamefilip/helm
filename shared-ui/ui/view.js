  function applyTheme(themeId = 'helm-default') {
    const safeTheme = ['helm-default', 'helm-rpg'].includes(themeId) ? themeId : 'helm-default';
    currentThemeId = safeTheme;
    document.body.classList.remove('theme-helm-default', 'theme-helm-rpg');
    document.body.classList.add(`theme-${safeTheme}`);
    document.querySelectorAll('[data-theme-select]').forEach(select => {
      select.value = safeTheme;
    });
    try { localStorage.setItem('helm.themeId', safeTheme); } catch (_) {}
  }

  function renderAppearanceSettings(settings = {}) {
    const themes = Array.isArray(settings.themes) && settings.themes.length
      ? settings.themes
      : [{ id: 'helm-default', name: 'Helm Default' }, { id: 'helm-rpg', name: 'Helm RPG' }];
    const selects = document.querySelectorAll('[data-theme-select]');
    selects.forEach(select => {
      const currentValue = select.value || currentThemeId;
      select.replaceChildren(...themes.map(theme => {
        const option = document.createElement('option');
        option.value = theme.id;
        option.textContent = theme.name;
        return option;
      }));
      select.value = settings.theme_id || currentValue || 'helm-default';
    });
    applyTheme(settings.theme_id || currentThemeId || 'helm-default');
  }

  function setWorkspaceView(view = 'chat') {
    const safeView = ['tasks', 'map', 'chat', 'file'].includes(view) ? view : 'chat';
    document.querySelectorAll('[data-workspace-tab]').forEach(button => {
      const active = button.dataset.workspaceTab === safeView;
      button.classList.toggle('active', active);
      button.setAttribute('aria-selected', String(active));
      // FILE tab exists only while a file is opened (peek, not a permanent mode)
      if (button.dataset.workspaceTab === 'file' && !active && safeView !== 'file') button.hidden = true;
    });
    document.querySelectorAll('[data-view]').forEach(panel => {
      panel.classList.toggle('active', panel.dataset.view === safeView);
    });
    if (safeView === 'chat') {
      requestAnimationFrame(() => {
        const thread = document.querySelector('[data-chat-thread]');
        if (thread) thread.scrollTop = thread.scrollHeight;
      });
    }
    if (safeView === 'map') {
      // M21: the MAP tab no longer owns a file tree; the sidebar tree is the
      // single source. Nothing to refresh here.
    }
    try { localStorage.setItem('helm.workspaceView', safeView); } catch (_) {}
  }

  // ── M16/M24: live run progress ─────────────────────────────────────────
  let liveProgressTimer = null;
  let liveProgressStartTime = null;

  function renderStageSteps(el, currentStage, runStatus) {
    const stages = ['input', 'plan', 'execute', 'review', 'output'];
    const labels = { input: 'Input', plan: 'Plan', execute: 'Run', review: 'Check', output: 'Done' };
    const currentIdx = stages.indexOf(currentStage || 'input');
    el.replaceChildren(...stages.map((stage, i) => {
      const step = document.createElement('span');
      step.className = 'stage-step';
      step.textContent = labels[stage] || stage;
      if (i < currentIdx || runStatus === 'completed') step.classList.add('done');
      else if (i === currentIdx) step.classList.add((runStatus === 'running' || runStatus === 'queued') ? 'active' : 'done');
      else step.classList.add('pending');
      return step;
    }));
  }

  function startLiveProgressPolling() {
    // M26 removed this body without a replacement, so the console fetched
    // events once and then froze while the run kept going. Poll here —
    // refreshLatestRun re-arms this whenever the run is still active and
    // stops it when the run reaches a terminal status.
    if (liveProgressTimer || runtimePollTimer) return;
    liveProgressTimer = setInterval(async () => {
      if (runtimePollTimer) { stopLiveProgressPolling(); return; }
      try { await refreshLatestRun(); } catch (_) {}
    }, 2500);
  }

  function stopLiveProgressPolling() {
    if (liveProgressTimer) {
      clearInterval(liveProgressTimer);
      liveProgressTimer = null;
    }
  }

  // ── M21: live folder tree in the left sidebar ───────────────────────────
