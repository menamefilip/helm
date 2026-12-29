  let hydrateRequestId = 0;
  async function hydrateState(mode = currentUiMode, preferredProjectSlug = null, preferredChatId = null) {
    const requestId = ++hydrateRequestId;
    const apiMode = UI_MODE_TO_API[normalizeMode(mode)] || 'work';
    const response = await fetch(`/api/state?mode=${encodeURIComponent(apiMode)}`);
    if (!response.ok) throw new Error('State API unavailable');
    const state = await response.json();
    // Drops stale responses: deletes/mode switches fire concurrent hydrates, and
    // an old payload arriving late wiped the just-selected chat (clone bug).
    if (requestId !== hydrateRequestId) return null;
    const projectList = document.querySelector('[data-project-list]');
    if (projectList) {
      const title = projectList.querySelector('.section-title-row') || projectList.querySelector('.section-title');
      const children = title ? [title] : [];
      if (Array.isArray(state.projects) && state.projects.length) {
        children.push(...state.projects.map(project => renderProject(project, preferredProjectSlug || state.active_project_slug)));
      } else { children.push(el('div', 'Žiadne projekty v tomto móde · klikni + folder', 'project')); }
      projectList.replaceChildren(...children);
    }
    if (!Array.isArray(state.projects) || state.projects.length === 0) {
      activeProject = null; activeChat = null;
      const activeName = document.querySelector('[data-active-project-name]');
      if (activeName) activeName.textContent = `Žiadny projekt · ${MODE_NAMES[currentUiMode] || currentUiMode}`;
      const activePath = document.querySelector('[data-active-project-path]');
      if (activePath) activePath.textContent = 'Vytvor nový working folder cez + folder';
      const summary = document.querySelector('[data-bob-summary]');
      if (summary) summary.textContent = 'V tomto móde zatiaľ nemáš žiadny projekt. Klikni + folder a vytvor nový workspace.';
      activeMessages = [];
      renderChatMessages([], 'V tomto móde zatiaľ nie je projekt. Vytvor + folder.');
      renderChats({ chats: [] }); renderRunEvents([]); renderProjectWorkspace(null);
      return null;
    }
    const nextProject = state.projects.find(project => project.slug === preferredProjectSlug)
      || state.projects.find(project => project.slug === state.active_project_slug) || state.projects[0];
    selectProject(nextProject);
    let nextChat = null;
    if (preferredChatId) {
      nextChat = (nextProject.chats || []).find(chat => chat.id === preferredChatId) || null;
      if (nextChat) selectChat(nextChat, { skipMessages: true });
    } else {
      // Restore the chat that was open before the reload/mode hydrate,
      // otherwise the next prompt silently creates a new chat.
      const savedId = Number(localStorage.getItem('helm.activeChatId'));
      const savedChat = savedId ? (nextProject.chats || []).find(chat => chat.id === savedId) || null : null;
      if (savedChat) selectChat(savedChat);
    }
    return nextChat;
  }
  function selectCreatedChatLocally(project, chat) {
    const projectWithChat = {
      ...project,
      chats: [...(project.chats || []).filter(existingChat => existingChat.id !== chat.id), chat]
    };
    selectProject(projectWithChat);
    selectChat(chat, { skipMessages: true });
  }
  async function createChatForPrompt(prompt) {
    if (window.location.protocol === 'file:' || !activeProject || isCreatingChatForPrompt) return null;
    const targetMode = currentUiMode;
    const targetProject = activeProject;
    const projectId = targetProject.id;
    const projectSlug = targetProject.slug;
    const title = String(prompt || '').replace(/\s+/g, ' ').trim().slice(0, 80) || 'Nový chat';
    const apiMode = UI_MODE_TO_API[normalizeMode(targetMode)] || 'sideproject';
    isCreatingChatForPrompt = true;
    syncComposerAvailability();
    try {
      const chat = await apiFetch(`/api/projects/${projectId}/chats`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, mode: apiMode })
      });
      setMode(targetMode);
      let createdChat = null;
      try {
        createdChat = await hydrateState(targetMode, projectSlug, chat.id);
      } catch (_) {}
      if (!createdChat || createdChat.id !== chat.id) {
        selectCreatedChatLocally(targetProject, chat);
        return chat;
      }
      return createdChat;
    } finally {
      isCreatingChatForPrompt = false;
      syncComposerAvailability();
    }
  }

  async function createNewChat() {
    if (window.location.protocol === 'file:' || !activeProject || isCreatingChatForPrompt) return;
    const title = window.prompt('Názov nového chatu:', 'Nový chat');
    if (!title || !title.trim()) return;
    try {
      await createChatForPrompt(title.trim());
    } catch (error) {
      renderChatWelcome(error.message || 'Chat sa nepodarilo vytvoriť.');
      renderNoActiveRun(error.message || 'Chat sa nepodarilo vytvoriť.');
    }
  }
  function openProjectModal() {
    if (window.location.protocol === 'file:') return;
    const modal = document.querySelector('[data-project-modal]');
    const choices = document.querySelector('.project-modal-choices');
    const browser = document.querySelector('[data-project-browser]');
    if (!modal) return;
    choices.hidden = false;
    browser.hidden = true;
    browserSelectedPath = '';
    browserCurrentPath = '';
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
  }

  function closeProjectModal() {
    const modal = document.querySelector('[data-project-modal]');
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }

  async function createNewProject() {
    if (window.location.protocol === 'file:') return;
    const name = window.prompt(`Názov nového folderu/projektu pre mód ${MODE_NAMES[currentUiMode] || currentUiMode}:`, 'Nový projekt');
    if (!name || !name.trim()) return;
    try {
      const project = await apiFetch('/api/projects', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim(), mode_default: currentApiMode(), description: MODE_NAMES[currentUiMode] || '' })
      });
      await hydrateState(currentUiMode, project.slug); hydrateWorkspaceTree().catch(() => {});
    } catch (error) { renderNoActiveRun(error.message || 'Projekt sa nepodarilo vytvoriť.'); }
  }
  async function showDirectoryBrowser() {
    const choices = document.querySelector('.project-modal-choices');
    const browser = document.querySelector('[data-project-browser]');
    if (!browser) return;
    choices.hidden = true;
    browser.hidden = false;
    await browseTo('');
  }

  async function browseTo(path) {
    const list = document.querySelector('[data-browser-list]');
    const pathEl = document.querySelector('[data-browser-path]');
    const upBtn = document.querySelector('[data-browser-up]');
    if (!list) return;
    list.replaceChildren(el('div', 'Načítavam...', 'browser-item'));
    try {
      const data = await apiFetch(`/api/browse${path ? '?path=' + encodeURIComponent(path) : ''}`);
      browserCurrentPath = data.path;
      browserSelectedPath = '';
      if (pathEl) pathEl.textContent = data.path;
      if (upBtn) upBtn.disabled = !data.parent;
      list.replaceChildren();
      if (data.directories.length === 0) {
        list.appendChild(el('div', 'Žiadne podadresáre', 'browser-item'));
      } else {
        data.directories.forEach(dir => {
          const item = el('div', '', 'browser-item');
          item.dataset.path = dir.path;
          item.append(el('span', '📁', 'icon'), el('span', dir.name));
          item.addEventListener('click', () => {
            document.querySelectorAll('.browser-item.selected').forEach(i => i.classList.remove('selected'));
            item.classList.add('selected');
            browserSelectedPath = dir.path;
          });
          item.addEventListener('dblclick', () => browseTo(dir.path));
          list.appendChild(item);
        });
      }
    } catch (error) {
      list.replaceChildren(el('div', `Chyba: ${error.message}`, 'browser-item'));
    }
  }

  async function browserGoUp() {
    if (!browserCurrentPath) return;
    try {
      const data = await apiFetch(`/api/browse?path=${encodeURIComponent(browserCurrentPath)}`);
      if (data.parent) {
        await browseTo(data.parent);
      }
    } catch (_) {}
  }

  async function openSelectedFolder() {
    const path = browserSelectedPath || browserCurrentPath;
    const nameInput = document.querySelector('[data-browser-project-name]');
    const name = nameInput?.value?.trim() || '';
    if (!path) return;
    try {
      const project = await apiFetch('/api/projects/open', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, name, mode_default: currentApiMode() })
      });
      closeProjectModal();
      await hydrateState(currentUiMode, project.slug);
      hydrateWorkspaceTree().catch(() => {});
    } catch (error) {
      renderNoActiveRun(error.message || 'Adresár sa nepodarilo otvoriť.');
    }
  }

  async function deleteProject(project) {
    if (window.location.protocol === 'file:') return;
    const confirmed = window.confirm(`Odstrániť projekt "${project.name || project.slug}"? Z Helmu sa odstránia jeho projektové dáta (chaty, správy, runy, ciele, úlohy, poznámky, pamäte, TEAM workflowy a metadáta súborov). Denné položky a Telegram inbox/outbox záznamy zostanú, ale bez väzby na projekt/chat/správu/run. Priečinok a súbory na disku zostanú nedotknuté.`);
    if (!confirmed) return;
    try {
      await apiFetch(`/api/projects/${project.id}`, { method: 'DELETE' });
      await hydrateState(currentUiMode); hydrateWorkspaceTree().catch(() => {});
    } catch (error) { renderNoActiveRun(error.message || 'Projekt sa nepodarilo zmazať.'); }
  }
  async function deleteChat(chat) {
    if (window.location.protocol === 'file:' || !activeProject) return;
    const confirmed = window.confirm(`Naozaj chceš zmazať chat "${chat.title || chat.id}"?`);
    if (!confirmed) return;
    try {
      await apiFetch(`/api/projects/${activeProject.id}/chats/${chat.id}`, { method: 'DELETE' });
      await hydrateState(currentUiMode, activeProject.slug);
    } catch (error) { renderNoActiveRun(error.message || 'Chat sa nepodarilo zmazať.'); }
  }
  async function hydrateWorkspaceTree() {
    const response = await fetch('/api/workspace/tree');
    if (!response.ok) throw new Error('Workspace API unavailable');
    const tree = await response.json();
    if (!tree.root) return;
    workspaceRoot = tree.root;

    setActiveProjectPath(activeProject
      ? `Aktívny workspace · ${projectWorkspacePath(activeProject)}`
      : `Aktívny workspace · ${tree.root}`);
  }

  function setProjectWorkspaceCollapsed(collapsed) {
    const panel = document.querySelector('[data-project-workspace]');
    const button = document.querySelector('[data-toggle-project-workspace]');
    if (!panel || !button) return;
    panel.classList.toggle('is-collapsed', collapsed);
    button.textContent = collapsed ? '+' : '−';
    button.setAttribute('aria-expanded', String(!collapsed));
    try { localStorage.setItem('helm.projectWorkspaceCollapsed', collapsed ? '1' : '0'); } catch (_) {}
  }

  function setPanelHidden(panelName, hidden) {
    const panel = document.querySelector('[data-project-workspace]');
    const button = document.querySelector('[data-toggle-project-panel]');
    if (!panel || !button || panelName !== 'project') return;
    panel.classList.toggle('is-hidden', hidden);
    button.classList.toggle('active', !hidden);
    button.setAttribute('aria-pressed', String(!hidden));
    try { localStorage.setItem('helm.projectPanelHidden', hidden ? '1' : '0'); } catch (_) {}
  }

  function setAgentConsoleCollapsed(collapsed) {
    const app = document.querySelector('.app');
    const consolePanel = document.querySelector('[data-agent-console]');
    const button = document.querySelector('[data-toggle-agent-console]');
    if (!app || !consolePanel || !button) return;
    app.classList.toggle('console-collapsed', collapsed);
    consolePanel.classList.toggle('is-collapsed', collapsed);
    button.textContent = collapsed ? '‹' : '›';
    button.setAttribute('aria-expanded', String(!collapsed));
    if (collapsed) app.style.setProperty('--right-panel-width', '0px');
    else if ((getComputedStyle(app).getPropertyValue('--right-panel-width') || '').trim() === '0px') app.style.setProperty('--right-panel-width', '430px');
    const resizer = document.querySelector('[data-resize-agent-console]');
    if (resizer) {
      const width = parseInt(getComputedStyle(app).getPropertyValue('--right-panel-width'), 10) || 0;
      resizer.setAttribute('aria-valuenow', String(width));
    }
    try {
      localStorage.setItem('helm.agentConsoleCollapsed', collapsed ? '1' : '0');
      localStorage.setItem('helm.agentConsoleWidth', collapsed ? '0' : String(parseInt(getComputedStyle(app).getPropertyValue('--right-panel-width'), 10) || 430));
    } catch (_) {}
  }

  function initLayoutControls() {
    const stopRunBtn = document.querySelector('[data-stop-run]');
    if (stopRunBtn) {
      stopRunBtn.addEventListener('click', async () => {
        const runId = lastConsoleRun?.id;
        if (!runId) return;
        stopRunBtn.disabled = true;
        try {
          await apiFetch(`/api/runs/${runId}/runtime/stop`, { method: 'POST' });
          renderNoActiveRun('Stop sa odoslal — run sa ukončuje.');
          await refreshLatestRun().catch(() => {});
        } catch (error) {
          renderNoActiveRun(`Stop zlyhal: ${error.message || error}`);
        } finally {
          stopRunBtn.disabled = false;
        }
      });
    }
    const app = document.querySelector('.app');
    const workspaceToggle = document.querySelector('[data-toggle-project-workspace]');
    const projectPanelToggle = document.querySelector('[data-toggle-project-panel]');
    const consoleToggle = document.querySelector('[data-toggle-agent-console]');
    const resizer = document.querySelector('[data-resize-agent-console]');
    if (!app) return;

    try {
      const demoConsole = new URLSearchParams(window.location.search).has('consoleDemo');
      if (localStorage.getItem('helm.layoutVersion') !== 'm11-run-loop-v1') {
        localStorage.setItem('helm.layoutVersion', 'm11-run-loop-v1');
        localStorage.removeItem('helm.projectWorkspaceCollapsed');
        localStorage.removeItem('helm.agentConsoleCollapsed');
        localStorage.removeItem('helm.agentConsoleWidth');
        localStorage.removeItem('helm.todayPanelHidden');
        localStorage.removeItem('helm.projectPanelHidden');
      }
      if (demoConsole) {
        localStorage.removeItem('helm.agentConsoleCollapsed');
        localStorage.setItem('helm.agentConsoleWidth', '430');
      }
      const storedWidthRaw = localStorage.getItem('helm.agentConsoleWidth');
      const storedWidth = storedWidthRaw === null ? NaN : Number(storedWidthRaw);
      if (Number.isFinite(storedWidth) && storedWidth > 0 && storedWidth <= 620) {
        app.style.setProperty('--right-panel-width', `${storedWidth}px`);
      }
      setProjectWorkspaceCollapsed(localStorage.getItem('helm.projectWorkspaceCollapsed') === '1');
      setPanelHidden('project', localStorage.getItem('helm.projectPanelHidden') === '1');
      setAgentConsoleCollapsed(localStorage.getItem('helm.agentConsoleCollapsed') === '1' || storedWidthRaw === '0');
    } catch (_) {}

    if (workspaceToggle) {
      workspaceToggle.addEventListener('click', () => {
        const panel = document.querySelector('[data-project-workspace]');
        setProjectWorkspaceCollapsed(!panel?.classList.contains('is-collapsed'));
      });
    }

    if (projectPanelToggle) {
      projectPanelToggle.addEventListener('click', () => {
        const panel = document.querySelector('[data-project-workspace]');
        setPanelHidden('project', !panel?.classList.contains('is-hidden'));
      });
    }

    if (consoleToggle) {
      consoleToggle.addEventListener('click', () => {
        const panel = document.querySelector('[data-agent-console]');
        setAgentConsoleCollapsed(!panel?.classList.contains('is-collapsed'));
      });
    }

    if (resizer) {
      let dragging = false;
      const applyConsoleWidth = nextWidth => {
        if (nextWidth <= 24) {
          app.style.setProperty('--right-panel-width', '0px');
          setAgentConsoleCollapsed(true);
          resizer.setAttribute('aria-valuenow', '0');
          try { localStorage.setItem('helm.agentConsoleWidth', '0'); } catch (_) {}
          return;
        }
        if (app.classList.contains('console-collapsed')) setAgentConsoleCollapsed(false);
        const visibleWidth = Math.max(260, Math.min(620, nextWidth));
        app.style.setProperty('--right-panel-width', `${visibleWidth}px`);
        resizer.setAttribute('aria-valuenow', String(visibleWidth));
        try { localStorage.setItem('helm.agentConsoleWidth', String(visibleWidth)); } catch (_) {}
      };
      const updateWidth = event => {
        if (!dragging) return;
        applyConsoleWidth(window.innerWidth - event.clientX - 26);
      };
      const currentWidth = () => parseInt(getComputedStyle(app).getPropertyValue('--right-panel-width'), 10) || 0;
      resizer.setAttribute('aria-valuenow', String(currentWidth()));
      resizer.addEventListener('keydown', event => {
        const step = event.shiftKey ? 48 : 24;
        if (event.key === 'ArrowLeft') {
          applyConsoleWidth(currentWidth() + step);
          event.preventDefault();
        } else if (event.key === 'ArrowRight') {
          applyConsoleWidth(currentWidth() - step);
          event.preventDefault();
        } else if (event.key === 'Home') {
          applyConsoleWidth(0);
          event.preventDefault();
        } else if (event.key === 'End') {
          applyConsoleWidth(430);
          event.preventDefault();
        }
      });
      resizer.addEventListener('pointerdown', event => {
        dragging = true;
        resizer.classList.add('is-dragging');
        resizer.setPointerCapture?.(event.pointerId);
        event.preventDefault();
      });
      window.addEventListener('pointermove', updateWidth);
      window.addEventListener('pointerup', () => {
        dragging = false;
        resizer.classList.remove('is-dragging');
      });
    }

    // ── Ľavý panel: ťahateľná hrana + rail pri stiahnutí ──────────────────
    const leftResizer = document.querySelector('[data-resize-left-panel]');
    const rail = document.querySelector('[data-left-rail]');
    const LEFT_MIN = 44;    // rail width — below this the panel is 'collapsed'
    const LEFT_OPEN_MIN = 160;
    const LEFT_MAX = 480;
    const setLeftCollapsed = collapsed => {
      app.classList.toggle('left-collapsed', collapsed);
      if (rail) rail.hidden = !collapsed;
      if (leftResizer) leftResizer.setAttribute('aria-valuenow', collapsed ? String(LEFT_MIN) : String(currentLeftWidth()));
    };
    const currentLeftWidth = () =>
      parseInt(getComputedStyle(app).getPropertyValue('--left-panel-width'), 10) || 260;
    const applyLeftWidth = nextWidth => {
      const railOnly = nextWidth < LEFT_OPEN_MIN / 2;
      const width = railOnly ? LEFT_MIN : Math.max(LEFT_OPEN_MIN, Math.min(LEFT_MAX, nextWidth));
      app.style.setProperty('--left-panel-width', `${width}px`);
      setLeftCollapsed(railOnly);
      if (leftResizer) leftResizer.setAttribute('aria-valuenow', String(width));
      try {
        localStorage.setItem('helm.leftPanelWidth', String(width));
        localStorage.setItem('helm.leftPanelCollapsed', railOnly ? '1' : '0');
      } catch (_) {}
    };
    try {
      const storedLeft = Number(localStorage.getItem('helm.leftPanelWidth'));
      if (Number.isFinite(storedLeft) && storedLeft > 0) {
        app.style.setProperty('--left-panel-width', `${storedLeft}px`);
        setLeftCollapsed(localStorage.getItem('helm.leftPanelCollapsed') === '1' || storedLeft <= LEFT_MIN);
      }
    } catch (_) {}
    if (leftResizer) {
      let leftDragging = false;
      let leftDragMoved = false;
      // Double-click snaps between rail and default width (VS Code parity).
      leftResizer.addEventListener('dblclick', () => {
        applyLeftWidth(app.classList.contains('left-collapsed') ? 260 : LEFT_MIN);
      });
      leftResizer.addEventListener('pointerdown', event => {
        leftDragging = true;
        leftDragMoved = false;
        leftResizer.classList.add('is-dragging');
        leftResizer.setPointerCapture?.(event.pointerId);
        event.preventDefault();
      });
      window.addEventListener('pointermove', event => {
        if (!leftDragging) return;
        leftDragMoved = true;
        applyLeftWidth(event.clientX - 26);
      });
      window.addEventListener('pointerup', () => {
        leftDragging = false;
        leftResizer.classList.remove('is-dragging');
      });
      leftResizer.addEventListener('keydown', event => {
        const step = event.shiftKey ? 48 : 24;
        const w = currentLeftWidth();
        if (event.key === 'ArrowRight') {
          // From the rail, one press reopens the panel (skip the 68..160 dead zone).
          applyLeftWidth(w <= LEFT_MIN ? 260 : w + step);
          event.preventDefault();
        } else if (event.key === 'ArrowLeft') {
          // Shrinks to the 160px floor, then one more press collapses to rail.
          applyLeftWidth(w <= LEFT_OPEN_MIN ? LEFT_MIN : w - step);
          event.preventDefault();
        } else if (event.key === 'Home') { applyLeftWidth(LEFT_MIN); event.preventDefault(); }
        else if (event.key === 'End') { applyLeftWidth(260); event.preventDefault(); }
      });
    }
    // Rail buttons: expand the panel (rail je viditeľný len pri stiahnutom paneli)
    document.querySelectorAll('[data-rail-section]').forEach(button => {
      button.addEventListener('click', () => {
        applyLeftWidth(260);
        const target = { projects: '[data-project-list]', folder: '[data-folder-card]', history: '.history' }[button.dataset.railSection];
        document.querySelector(target)?.scrollIntoView({ block: 'nearest' });
      });
    });
  }

  async function refreshModelChip() {
    // Chip lives in the console strip AND the full-width status bar.
    const chips = document.querySelectorAll('[data-status-model]');
    if (!chips.length) return;
    try {
      const data = await apiFetch('/api/runtime/model');
      const ok = data && data.available === true;
      chips.forEach(chip => {
        if (!ok) { chip.hidden = true; return; }
        chip.hidden = false;
        chip.textContent = `${data.model}`.slice(0, 40);
        chip.title = `Model: ${data.model} · Provider: ${data.provider}`;
      });
    } catch (_) {
      chips.forEach(chip => { chip.hidden = true; });
    }
  }

  async function applyEnvBadge() {
    // Non-production instances get a visible marker in the topbar. Deliberately
    // fail-soft: a missing /health field must never block the UI from booting.
    let info = null;
    try {
      const response = await fetch('/health');
      if (!response.ok) return;
      info = await response.json();
    } catch (err) {
      return;
    }
    if (!info || !info.env || String(info.env).toLowerCase() === 'live') return;

    const brand = document.querySelector('.brand');
    if (!brand || brand.querySelector('[data-env-badge]')) return;

    const badge = el('span', String(info.label || info.env).toUpperCase());
    badge.setAttribute('data-env-badge', String(info.env));
    badge.className = 'env-badge';
    badge.title = `Instance: ${info.label || info.env} — not production`;
    brand.appendChild(badge);
    document.body.setAttribute('data-helm-env', String(info.env));
  }

  document.addEventListener('DOMContentLoaded', () => {
    // Mark non-production instances visibly. Dev (8791) and Live (8790) are
    // otherwise identical on screen, which makes it easy to test against the
    // wrong one -- the same confusion that made the missing dev/prod split risky.
    if (window.location.protocol !== 'file:') {
      applyEnvBadge().catch(() => {});
      refreshModelChip().catch(() => {});
    }

    // Pridaj click handlery na mode buttony
    const modeMap = { 'Učenie': 'ucenie', 'Práca': 'praca', 'Sideprojekt': 'sideprojekt', 'LEARN': 'ucenie', 'WORK': 'praca', 'SIDE': 'sideprojekt' };
    document.querySelectorAll('.mode').forEach(btn => {
      btn.addEventListener('click', () => {
        const mode = modeMap[btn.textContent.trim()];
        if (!mode) return;
        if (isCreatingChatForPrompt) return;
        setMode(mode);
        if (window.location.protocol !== 'file:') hydrateState(mode).catch(() => {});
      });
    });

    const newProjectButton = document.querySelector('[data-new-project]');
    if (newProjectButton) newProjectButton.addEventListener('click', openProjectModal);
    const newChatButton = document.querySelector('[data-new-chat]');
    if (newChatButton) newChatButton.addEventListener('click', createNewChat);

    const projectModalClose = document.querySelector('[data-project-modal-close]');
    if (projectModalClose) projectModalClose.addEventListener('click', closeProjectModal);
    const projectModalOverlay = document.querySelector('[data-project-modal]');
    if (projectModalOverlay) {
      projectModalOverlay.addEventListener('click', event => {
        if (event.target === projectModalOverlay) closeProjectModal();
      });
    }
    const projectChoiceNew = document.querySelector('[data-project-choice-new]');
    if (projectChoiceNew) projectChoiceNew.addEventListener('click', () => {
      closeProjectModal();
      createNewProject();
    });
    const projectChoiceOpen = document.querySelector('[data-project-choice-open]');
    if (projectChoiceOpen) projectChoiceOpen.addEventListener('click', showDirectoryBrowser);
    const browserUp = document.querySelector('[data-browser-up]');
    if (browserUp) browserUp.addEventListener('click', () => browserGoUp());
    const browserOpen = document.querySelector('[data-browser-open]');
    if (browserOpen) browserOpen.addEventListener('click', () => openSelectedFolder().catch(() => {}));

    const saveContextButton = document.querySelector('[data-save-project-context]');
    if (saveContextButton) saveContextButton.addEventListener('click', () => saveProjectContext().catch(() => {}));


    const telegramCaptureButton = document.querySelector('[data-telegram-capture-submit]');
    if (telegramCaptureButton) telegramCaptureButton.addEventListener('click', () => simulateTelegramIngestFromUi().catch(() => {}));
    const telegramCaptureInput = document.querySelector('[data-telegram-capture-input]');
    if (telegramCaptureInput) {
      telegramCaptureInput.addEventListener('keydown', event => {
        if (event.key === 'Enter') simulateTelegramIngestFromUi().catch(() => {});
      });
    }
    const telegramRefreshButton = document.querySelector('[data-refresh-telegram-sync]');
    if (telegramRefreshButton) telegramRefreshButton.addEventListener('click', () => refreshTelegramSyncPanel().catch(() => renderTelegramSyncPanel(null)));
    const telegramReportButton = document.querySelector('[data-telegram-prepare-report]');
    if (telegramReportButton) telegramReportButton.addEventListener('click', () => prepareTelegramReportOutboxFromUi().catch(() => {}));

    const createGoalButton = document.querySelector('[data-create-project-goal]');
    if (createGoalButton) createGoalButton.addEventListener('click', () => createProjectGoalFromUi().catch(() => {}));
    const newGoalInput = document.querySelector('[data-new-goal-title]');
    if (newGoalInput) {
      newGoalInput.addEventListener('keydown', event => {
        if (event.key === 'Enter') createProjectGoalFromUi().catch(() => {});
      });
    }

    const sendButton = document.querySelector('[data-send-run]');
    if (sendButton) sendButton.addEventListener('click', createMessageAndRun);    // M21: the MAP-tab tree refresh button is gone; the sidebar's `rescan map`
    // button now re-renders the folder tree.
    document.querySelectorAll('[data-console-mode]').forEach(button => {
      button.addEventListener('click', () => setConsoleMode(button.dataset.consoleMode));
    });
    document.querySelectorAll('[data-console-activity-tab]').forEach(button => {
      button.addEventListener('click', () => setConsoleActivityTab(button.dataset.consoleActivityTab));
    });
    const closeActivityButton = document.querySelector('[data-close-activity-detail]');
    if (closeActivityButton) closeActivityButton.addEventListener('click', closeActivityDetail);
    applyConsoleMode();    document.querySelectorAll('[data-theme-select]').forEach(themeSelect => {
      themeSelect.addEventListener('change', event => updateTheme(event.target.value).catch(error => renderNoActiveRun(error.message || 'Theme update zlyhal.')));
    });
    document.querySelectorAll('[data-workspace-tab]').forEach(tab => {
      tab.addEventListener('click', () => setWorkspaceView(tab.dataset.workspaceTab));
    });
    const settingsOpen = document.querySelector('[data-settings-open]');
    if (settingsOpen) settingsOpen.addEventListener('click', () => setSettingsOpen(true));
    const settingsClose = document.querySelector('[data-settings-close]');
    if (settingsClose) settingsClose.addEventListener('click', () => setSettingsOpen(false));
    const settingsOverlay = document.querySelector('[data-settings-overlay]');
    if (settingsOverlay) settingsOverlay.addEventListener('click', event => {
      if (event.target === settingsOverlay) setSettingsOpen(false);
    });
    const mapExpand = document.querySelector('[data-map-expand]');
    if (mapExpand) mapExpand.addEventListener('click', () => renderNoActiveRun('MAP preview je pripravený. Funkčný codebase map explorer bude ďalší krok.'));
    const rescanMap = document.querySelector('[data-rescan-map]');
    if (rescanMap) rescanMap.addEventListener('click', () => renderFolderTree(null, activeProject?.id).catch(() => {}));
    const openVscode = document.querySelector('[data-open-vscode]');
    if (openVscode) {
      openVscode.addEventListener('click', () => {
        const folderPath = document.querySelector('[data-folder-path]');
        const fullPath = folderPath?.dataset?.fullPath || folderPath?.textContent || '';
        if (fullPath) window.open(`vscode://vscode-remote/ssh-remote+home-server${fullPath}`, '_blank');
      });
    }
    const editSourceRoot = document.querySelector('[data-edit-source-root]');
    if (editSourceRoot) {
      editSourceRoot.addEventListener('click', async () => {
        if (!activeProject) { renderNoActiveRun('Najprv vyber projekt.'); return; }
        const current = activeProject.source_root || '';
        const next = window.prompt(
          'Source root projektu (adresár repa, na ktorom runy pracujú).\nPonechaj prázdne pre predvolený workspace.',
          current,
        );
        if (next === null) return;
        try {
          await apiFetch(`/api/projects/${activeProject.id}/source-root`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ source_root: next.trim() }),
          });
          await loadState().catch(() => {});
          await renderFolderTree(null, activeProject?.id).catch(() => {});
          renderNoActiveRun(next.trim() ? `Source root nastavený: ${next.trim()}` : 'Source root vymazaný.');
        } catch (error) {
          renderNoActiveRun(`Source root sa nepodarilo uložiť: ${error.message || error}`);
        }
      });
    }
    const folderPath = document.querySelector('[data-folder-path]');
    if (folderPath) {
      folderPath.addEventListener('click', () => {
        const fullPath = folderPath.dataset.fullPath || folderPath.textContent;
        navigator.clipboard.writeText(fullPath).then(() => {
          folderPath.classList.add('is-copied');
          const original = folderPath.textContent;
          folderPath.textContent = '✓ skopírované';
          setTimeout(() => {
            folderPath.classList.remove('is-copied');
            folderPath.textContent = original;
          }, 1200);
        }).catch(() => {});
      });
    }
    applyConsoleMode();
    initLayoutControls();
    const promptInput = document.querySelector('[data-prompt-input]');
    if (promptInput) {
      const autoGrow = () => {
        promptInput.style.height = 'auto';
        promptInput.style.height = Math.min(promptInput.scrollHeight, 200) + 'px';
      };
      promptInput.addEventListener('input', autoGrow);
      promptInput.addEventListener('input', () => scheduleTierPreview(promptInput.value));
      promptInput.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.shiftKey) {
          event.preventDefault();
          createMessageAndRun();
          if (promptInput) promptInput.style.height = 'auto';
        }
      });
      autoGrow();
      scheduleTierPreview(promptInput.value);
    }
    initTierBadge();
    initComposerAttachments();
    attachTerminalSessionEvents();
    initTreeSearch();
    initGitActions();
    initTreeFileOps();
    initShellPanel();
    document.querySelector('[data-file-viewer-save]')?.addEventListener('click', saveOpenFile);

    // Nastav default a skus hydrataciu cez API. Pri file:// zostane staticky fallback.
    // P3.20: obnov posledný uložený mód a projekt namiesto hardcodovaného sideprojekt.
    const bootMode = savedUiMode();
    const bootProjectSlug = savedProjectSlug();
    applyTheme(localStorage.getItem('helm.themeId') || 'helm-default');
    setWorkspaceView('chat');
    setMode(bootMode);
    if (window.location.protocol !== 'file:') {
      hydrateState(bootMode, bootProjectSlug).catch(() => {});
      hydrateWorkspaceTree().catch(() => {});
      renderFolderTree().catch(() => {});
      refreshTelegramSyncPanel().catch(() => {});
      refreshSettings().catch(() => {});
    } else {
      refreshSettings().catch(() => {});
      renderRunEvents([]);
    }
    if (new URLSearchParams(window.location.search).has('consoleDemo')) renderRunEvents([]);
  });

  // ── M24: SSE client + browser notifications ──────────────────────────
  let sseEventSource = null;
  let sseReconnectTimer = null;

  function setupNotifications() {
    if (!('Notification' in window)) return;
    if (Notification.permission === 'default') {
      // Ask on next user interaction to avoid annoying prompt
      document.addEventListener('click', function askOnce() {
        Notification.requestPermission().catch(() => {});
        document.removeEventListener('click', askOnce);
      }, { once: true });
    }
  }

  function showBrowserNotification(title, body, tag) {
    if (!('Notification' in window) || Notification.permission !== 'granted') return;
    try {
      new Notification(title, { body, tag, silent: false });
    } catch (_) { /* notification failed — ignore */ }
  }

  function connectSSE() {
    if (window.location.protocol === 'file:') return;
    if (sseEventSource) sseEventSource.close();

    const es = new EventSource('/api/events/stream');
    sseEventSource = es;

    es.addEventListener('connected', () => {
      console.log('[SSE] connected');
      const dot = document.querySelector('[data-console-status-dot]');
      if (dot) dot.classList.add('is-live');
    });

    es.addEventListener('run_completed', (e) => {
      const data = JSON.parse(e.data);
      showBrowserNotification(
        `Run #${data.run_id} dokončený`,
        data.reason || 'Hotovo',
        `run-${data.run_id}`
      );
      // Refresh UI if this is the active run
      if (lastConsoleRun && lastConsoleRun.id === data.run_id) {
        refreshTerminalOutput().catch(() => {});
      }
    });

    es.addEventListener('run_failed', (e) => {
      const data = JSON.parse(e.data);
      showBrowserNotification(
        `Run #${data.run_id} zlyhal`,
        data.error || 'Chyba',
        `run-${data.run_id}`
      );
      if (lastConsoleRun && lastConsoleRun.id === data.run_id) {
        refreshTerminalOutput().catch(() => {});
      }
    });

    es.addEventListener('run_needs_attention', (e) => {
      const data = JSON.parse(e.data);
      showBrowserNotification(
        `Run #${data.run_id} vyžaduje pozornosť`,
        data.reason || 'Potrebné schválenie',
        `run-${data.run_id}`
      );
    });

    es.addEventListener('run_waiting_for_tokens', (e) => {
      const data = JSON.parse(e.data);
      // Don't notify for this — it's expected, just update UI
      if (lastConsoleRun && lastConsoleRun.id === data.run_id) {
      }
    });

    es.onerror = () => {
      // EventSource auto-reconnects, but update the status dot
      const dot = document.querySelector('[data-console-status-dot]');
      if (dot) dot.classList.remove('is-live');
    };
  }

  // Initialize on load
  if (window.location.protocol !== 'file:') {
    setupNotifications();
    // Small delay to let hydration finish
    setTimeout(connectSSE, 1000);
  }

  // ── M24: Mobile console toggle ────────────────────────────────────────
  document.addEventListener('click', (e) => {
    const toggle = e.target.closest('[data-mobile-console-toggle]');
    if (toggle) {
      const right = document.querySelector('.right');
      if (right) right.classList.toggle('is-open');
    }
  });
