  const AVATARS = {
    praca:       'assets/bob-praca.png',
    ucenie:      'assets/bob-ucenie.png',
    sideprojekt: 'assets/bob-sideprojekt.png'
  };

  const MODE_LABELS = {
    praca:       'WORK',
    ucenie:      'STUDY',
    sideprojekt: 'SIDE'
  };

  const MODE_NAMES = {
    praca:       'Práca',
    ucenie:      'Učenie',
    sideprojekt: 'Sideprojekt'
  };

  const API_MODE_TO_UI = {
    work: 'praca',
    learning: 'ucenie',
    sideproject: 'sideprojekt'
  };

  const UI_MODE_TO_API = {
    praca: 'work',
    ucenie: 'learning',
    sideprojekt: 'sideproject'
  };

  // P3.20: reload must restore the last chosen mode/project, not a hardcoded default.
  const HELM_UI_MODE_KEY = 'helm.uiMode';
  const HELM_ACTIVE_PROJECT_KEY = 'helm.activeProjectSlug';
  const HELM_KNOWN_MODES = ['praca', 'ucenie', 'sideprojekt'];
  function savedUiMode() {
    try {
      const stored = localStorage.getItem(HELM_UI_MODE_KEY);
      if (HELM_KNOWN_MODES.includes(stored)) return stored;
    } catch (_) {}
    return 'sideprojekt';
  }
  function savedProjectSlug() {
    try {
      const stored = localStorage.getItem(HELM_ACTIVE_PROJECT_KEY);
      if (stored) return stored;
    } catch (_) {}
    return null;
  }

  let activeProject = null;
  let activeChat = null;
  let activeRun = null;
  let activeMessages = [];
  let messageRefreshRequestId = 0;
  let isSendingMessage = false;
  let isCreatingChatForPrompt = false;
  let activeArtifacts = [];
  let activeRunStages = [];
  let activeRunAttention = { needsAttention: false, reason: '', details: {} };
  // C6: per-run token usage from /stages (null until a run is loaded)
  let activeRunUsage = null;
  let activeTeamWorkflows = [];
  let selectedArtifact = null;
  let workspaceRoot = '';
  let currentUiMode = 'praca';
  let safetyPolicyEnabled = true;
  let currentThemeId = 'helm-default';
  let currentDailyPlan = null;
  let selectedConsoleEventKey = '';
  let consoleActivityTab = localStorage.getItem('helm-console-activity-tab') || 'tools';
  let lastConsoleEvents = [];
  let lastConsoleRun = null;
  let consoleMode = 'expert';
  let runtimePollTimer = null;
  let runtimePollStartedAt = 0;
  let runtimePollRunId = null;
  let runtimeStartInFlight = false;
  let telegramSyncState = null;
  const DEMO_CONSOLE_EVENTS = [
    { id: 'd1', type: 'thought_summary', created_at: new Date().toISOString(), payload: { message: 'Load Hermes + router context before touching Bob behavior.' } },
    { id: 'd2', type: 'thought_summary', created_at: new Date().toISOString(), payload: { message: 'Read nearest vault contracts, then backup before editing.' } },
    { id: 'd3', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'skill_view', icon: '📚', target: '"hermes-agent"', status: 'ok' } },
    { id: 'd4', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'session_search', icon: '🔍', target: 'recall: "halucinovat halucináciam ..."', status: 'ok' } },
    { id: 'd5', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'skill_view', icon: '📚', target: '"filip-adaptive-router"', status: 'ok' } },
    { id: 'd6', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'search_files', icon: '🔎', target: '"*"', count: 2, status: 'ok' } },
    { id: 'd7', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'read_file', icon: '📖', target: '/home/filip/ObsidianVault/Agents/AGENTS.md', status: 'ok' } },
    { id: 'd8', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'read_file', icon: '📖', target: '/home/filip/ObsidianVault/Agents/Bob/SOUL.md', status: 'ok' } },
    { id: 'd9', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'todo', icon: '📋', target: 'planning 4 task(s)', status: 'ok' } },
    { id: 'd10', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'terminal', icon: '💻', target: 'mkdir -p /home/filip/ObsidianVault/Ag...', status: 'ok' } },
    { id: 'd11', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'write_file', icon: '✍️', target: '/home/filip/ObsidianVault/Agent-Share...', status: 'ok' } },
    { id: 'd12', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'patch', icon: '🔧', target: '/home/filip/ObsidianVault/Agent-Share...', status: 'ok' } },
    { id: 'd13', type: 'tool_call', created_at: new Date().toISOString(), payload: { name: 'memory', icon: '🧠', target: '~user: "Filip má 17; volá as"', count: 2, status: 'ok' } },
    { id: 'd14', type: 'verification', created_at: new Date().toISOString(), payload: { name: 'verify', icon: '✅', message: 'backups-ok', status: 'ok' } },
    { id: 'd15', type: 'result', created_at: new Date().toISOString(), payload: { message: 'Created session-health protocol, handoff template, and verified files.' } },
  ];
  function localIsoDate(date = new Date()) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }
  const todayIsoDate = localIsoDate();
  const EDITABLE_ARTIFACTS = new Set(['input.md', 'run-contract.md', 'plan.md', 'output.md', 'review.md']);
  const CHAT_COMMANDS = [
    '/help — zobrazí tieto lokálne commandy',
    '/clear — vyčistí aktuálny chat view bez mazania server histórie',
    '/tasks · /map · /chat — prepne stredný workspace tab',
    '/theme default|rpg — prepne appearance theme lokálne aj cez settings API, keď je dostupné'
  ];

  function normalizeMode(mode) {
    return API_MODE_TO_UI[mode] || mode || 'praca';
  }

  function projectMode(project) {
    return project?.mode_default || project?.mode || 'work';
  }

  function projectWorkspacePath(project) {
    if (project?.root_path) return project.root_path;
    const root = workspaceRoot || '/home/filip/helm';
    const mode = projectMode(project);
    const domain = mode === 'learning' ? 'school' : 'ai-it';
    return `${root}/domains/${domain}/active/${project?.slug || 'project'}`;
  }

  function setActiveProjectPath(fullText) {
    const node = document.querySelector('[data-active-project-path]');
    if (!node) return;
    node.title = fullText;   // full workspace path on hover
    node.textContent = fullText;
  }

  function setMode(mode) {
    mode = normalizeMode(mode);
    currentUiMode = mode;
    // P3.20: remember the explicit mode choice across reloads.
    if (HELM_KNOWN_MODES.includes(mode)) {
      try { localStorage.setItem(HELM_UI_MODE_KEY, mode); } catch (_) {}
    }

    // Odstran vsetky mode triedy
    document.body.classList.remove('mode-praca', 'mode-ucenie', 'mode-sideprojekt');
    document.body.classList.add('mode-' + mode);

    // Aktualizuj avatar
    const avatarImg = document.querySelector('.avatar img');
    if (avatarImg) avatarImg.src = AVATARS[mode];

    // Aktualizuj mode badge
    document.querySelectorAll('.mode-badge').forEach(badge => {
      badge.textContent = MODE_LABELS[mode];
    });

    // Aktualizuj aktivny button
    document.querySelectorAll('.mode').forEach(btn => btn.classList.remove('active'));
    const modeMap = { 'Učenie': 'ucenie', 'Práca': 'praca', 'Sideprojekt': 'sideprojekt', 'LEARN': 'ucenie', 'WORK': 'praca', 'SIDE': 'sideprojekt' };
    document.querySelectorAll('.mode').forEach(btn => {
      if (modeMap[btn.textContent.trim()] === mode) btn.classList.add('active');
    });
  }

  function renderProject(project, activeSlug) {
    const card = document.createElement('div');
    card.className = 'project' + (project.slug === activeSlug ? ' active' : '');
    card.dataset.projectSlug = project.slug || '';

    const name = document.createElement('div');
    name.className = 'name';
    name.textContent = project.name || project.slug || 'Projekt';

    const meta = document.createElement('div');
    meta.className = 'meta';
    const mode = document.createElement('span');
    mode.textContent = MODE_NAMES[normalizeMode(projectMode(project))] || projectMode(project) || 'Projekt';
    const detail = document.createElement('span');
    detail.textContent = `${(project.chats || []).length} chaty`;
    meta.append(mode, detail);

    const deleteBtn = document.createElement('button');
    deleteBtn.className = 'mini-action project-delete';
    deleteBtn.type = 'button';
    deleteBtn.textContent = '×';
    deleteBtn.title = 'Zmazať projekt';
    deleteBtn.setAttribute('aria-label', `Zmazať projekt ${project.name || project.slug}`);
    deleteBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      deleteProject(project);
    });

    card.append(name, meta, deleteBtn);
    card.addEventListener('click', () => selectProject(project));
    return card;
  }

  function renderChats(project) {
    const chatList = document.querySelector('[data-chat-list]');
    if (!chatList || !project || !Array.isArray(project.chats)) return;
    if (!project.chats.length) {
      const row = document.createElement('div');
      row.className = 'chat-row';
      row.append(document.createTextNode('Žiadne chaty · klikni + chat'));
      chatList.replaceChildren(row);
      return;
    }
    chatList.replaceChildren(...project.chats.map(chat => {
      const row = document.createElement('div');
      row.className = 'chat-row' + (activeChat && activeChat.id === chat.id ? ' active' : '');
      row.dataset.chatId = chat.id;
      const dot = document.createElement('span');
      dot.className = 'dot';
      row.append(dot, document.createTextNode(chat.title || `Chat ${chat.id}`));
      row.addEventListener('click', () => selectChat(chat));

      const deleteBtn = document.createElement('button');
      deleteBtn.className = 'mini-action chat-delete';
      deleteBtn.type = 'button';
      deleteBtn.textContent = '×';
      deleteBtn.title = 'Zmazať chat';
      deleteBtn.setAttribute('aria-label', `Zmazať chat ${chat.title || chat.id}`);
      deleteBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        deleteChat(chat);
      });
      row.append(deleteBtn);
      return row;
    }));
  }

  function selectProject(project) {
    if (!project) return;
    // Re-selecting the same project must not drop the open chat: nulling it
    // here made every later prompt create a duplicate chat ("the first clone").
    // No list lookup: a stale hydrate payload may not contain the chat yet.
    const switchingProject = Boolean(activeProject) && project.id !== activeProject.id;
    const keepChat = Boolean(activeProject) && project.id === activeProject.id && Boolean(activeChat);
    if (!keepChat) {
      activeChat = null; activeMessages = []; activeRun = null;
      // Only drop the remembered chat when the user actually switched projects:
      // hydrateState calls selectProject on load with activeProject === null,
      // and wiping the key there defeated reload restore.
      if (switchingProject) { try { localStorage.removeItem('helm.activeChatId'); } catch (_) {} }
    }
    activeProject = project;
    // P3.20: remember the chosen project so a reload lands back on it.
    if (project.slug) {
      try { localStorage.setItem(HELM_ACTIVE_PROJECT_KEY, String(project.slug)); } catch (_) {}
    }
    document.querySelectorAll('[data-project-list] .project').forEach(node => node.classList.remove('active'));
    const activeName = document.querySelector('[data-active-project-name]');
    if (activeName) activeName.textContent = project.name || project.slug;
    setActiveProjectPath(`Aktívny workspace · ${projectWorkspacePath(project)}`);
    setMode(projectMode(project)); renderChats(project);
    renderRunEvents([]);
    refreshMessages().catch(() => renderChatMessages([], 'Správy sa nepodarilo načítať.'));
    refreshProjectWorkspace().catch(() => renderProjectWorkspace(null));
    renderFolderTree(null, project?.id).catch(() => {});
    refreshContextMeter().catch(() => renderContextMeter(null));
  }
  function selectChat(chat, { skipMessages = false } = {}) {
    if (!chat) return;
    activeChat = chat; activeMessages = [];
    try { localStorage.setItem('helm.activeChatId', String(chat.id)); } catch (_) {}
    if (chat?.mode) setMode(chat.mode);
    renderChats(activeProject); updateChatHeader();
    if (!skipMessages) refreshMessages().catch(() => renderChatMessages([], 'Správy sa nepodarilo načítať.'));
    refreshLatestRun().catch(() => renderNoActiveRun('Active run API nedostupné.'));
    refreshContextMeter().catch(() => renderContextMeter(null));
  }
  function updateChatHeader() {
    const title = document.querySelector('[data-chat-title]');
    if (title) title.textContent = activeChat?.title || 'Chat s Bobom';
    const summary = document.querySelector('[data-bob-summary]');
    if (summary) {
      const projectName = activeProject?.name || activeProject?.slug || 'projekt';
      summary.textContent = activeChat
        ? `${projectName} · plain text chat. Agent Console vpravo je debug/run pohľad.`
        : 'Vyber chat alebo vytvor nový cez + chat.';
    }
  }

  async function refreshContextMeter() {
    if (window.location.protocol === 'file:' || !activeChat) return renderContextMeter(null);
    const data = await apiFetch(`/api/chats/${activeChat.id}/context-meter`);
    renderContextMeter(data);
  }

  function renderContextMeter(data) {
    const percent = Math.max(0, Math.min(100, Number(data?.percent || 0)));
    const label = document.querySelector('[data-context-label]');
    const meter = document.querySelector('[data-context-meter]');
    const wrap = document.querySelector('[data-context-inline]');
    if (label) label.textContent = `Context ${percent}%`;
    if (meter) meter.style.width = `${percent}%`;
    if (wrap) {
      wrap.classList.toggle('is-warn', percent >= 50 && percent < 75);
      wrap.classList.toggle('is-hot', percent >= 75);
      if (data) wrap.title = `${data.used_chars || 0}/${data.limit_chars || 0} chars · ${data.message_count || 0} messages · ${data.project_context_chars || 0} project context chars`;
    }
  }

  async function refreshEverydayWorkspace() {
    // Today UI is intentionally removed; keep this shim so older handlers stay harmless.
    await refreshTelegramSyncPanel().catch(() => renderTelegramSyncPanel(null));
  }

  async function refreshTelegramSyncPanel() {
    if (window.location.protocol === 'file:') return renderTelegramSyncPanel(null);
    const data = await apiFetch('/api/telegram/sync');
    telegramSyncState = data;
    renderTelegramSyncPanel(data);
  }

  function renderTelegramSyncPanel(data) {
    const status = document.querySelector('[data-telegram-latest-sync]');
    const inline = document.querySelector('[data-telegram-sync-status]');
    const inboxCount = data?.counts?.inbox_new || 0;
    const outboxCount = data?.counts?.outbox_draft || 0;
    if (status) status.textContent = data ? `Auto-read · inbox new ${inboxCount} · outbox drafts ${outboxCount}` : 'Auto-read preview · API nedostupné';
    if (inline) inline.textContent = 'Practical Autonomy: Telegram read/sync beží, auto-send je stále blokovaný.';
    renderTelegramList('[data-telegram-inbox]', data?.inbox || [], item => ({
      title: item.content || 'Telegram item',
      chip: item.status || 'new',
      meta: [item.sender_name || item.sender_username || item.source || 'telegram', item.created_at || ''].filter(Boolean).join(' · ')
    }));
    renderTelegramList('[data-telegram-outbox]', data?.outbox || [], item => ({
      title: item.kind === 'run_report' ? `Run report · ${(item.content || '').split('\n')[1] || 'draft'}` : (item.content || 'Draft'),
      chip: item.status || 'draft',
      meta: item.target_label || 'Telegram target unresolved'
    }));
  }

  function renderTelegramList(selector, items, mapItem) {
    const node = document.querySelector(selector);
    if (!node) return;
    const rows = (items || []).slice(0, 5).map(item => {
      const mapped = mapItem(item);
      const row = el('div', '', 'telegram-row');
      const text = el('span', `${String(mapped.title || '').slice(0, 90)}${mapped.meta ? ` · ${mapped.meta}` : ''}`);
      row.append(text, el('span', mapped.chip || 'draft', 'telegram-chip'));
      return row;
    });
    node.replaceChildren(...(rows.length ? rows : [el('p', '—')]));
  }

  async function simulateTelegramIngestFromUi() {
    if (window.location.protocol === 'file:') return;
    const input = document.querySelector('[data-telegram-capture-input]');
    const status = document.querySelector('[data-telegram-sync-status]');
    const content = (input?.value || '').trim();
    if (!content) return;
    if (status) status.textContent = 'Ukladám Telegram item lokálne…';
    try {
      await apiFetch('/api/telegram/inbox', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, source: 'helm_ui_simulation', sender_name: 'Telegram local simulation', chat_id: activeChat?.id || null, metadata: { local_only: true, dry_run: true } })
      });
      if (input) input.value = '';
      if (status) status.textContent = 'Zachytené lokálne. Nič nebolo odoslané.';
      await refreshTelegramSyncPanel();
    } catch (error) {
      if (status) status.textContent = `Telegram capture zlyhal: ${error.message || 'API error'}`;
      throw error;
    }
  }

  async function prepareTelegramReportOutboxFromUi() {
    if (window.location.protocol === 'file:' || !activeRun) return;
    const status = document.querySelector('[data-telegram-sync-status]');
    if (status) status.textContent = 'Pripravujem lokálny Telegram report draft…';
    try {
      await apiFetch(`/api/runs/${activeRun.id}/telegram-report`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_label: 'Telegram Home (draft)', include_artifact_path: true })
      });
      if (status) status.textContent = 'Report draft pripravený lokálne. External send stále blokovaný.';
      await refreshTelegramSyncPanel();
      await refreshMessages().catch(() => {});
      await refreshLatestRun().catch(() => {});
    } catch (error) {
      if (status) status.textContent = `Report draft zlyhal: ${error.message || 'API error'}`;
      throw error;
    }
  }

  async function refreshProjectWorkspace() {
    if (window.location.protocol === 'file:' || !activeProject) return renderProjectWorkspace(null);
    const projectId = activeProject.id;
    const data = await apiFetch(`/api/projects/${projectId}/workspace`);
    if (!activeProject || activeProject.id !== projectId) return;
    renderProjectWorkspace(data);
  }

  function renderProjectWorkspace(data) {
    const wrap = document.querySelector('[data-project-workspace]');
    if (!wrap) return;
    const context = document.querySelector('[data-project-context]');
    if (context) context.value = data?.context?.content || '';
    renderProjectGoals(data?.goals || []);
    renderWorkspaceList('[data-project-tasks]', (data?.tasks || []).filter(item => item.status !== 'done').slice(0, 5), item => `${item.title || 'task'} · P${item.priority || 2}`);
    renderWorkspaceList('[data-project-files]', (data?.files || []).filter(item => item.pinned !== false).slice(0, 5), item => `${item.label || item.path || 'file'}`);
    renderWorkspaceList('[data-project-notes]', (data?.notes || []).slice(-5), item => `${item.title || 'note'}`);
    renderWorkspaceList('[data-project-run-history]', (data?.run_history || []).slice(0, 5), item => `#${item.id} · ${item.status || 'run'} · ${(item.prompt || '').slice(0, 28)}`);
    renderWorkspaceList('[data-project-run-summaries]', (data?.run_summaries || []).slice(0, 5), item => {
      const label = `#${item.run_id}${item.summary ? ' · ' + item.summary.slice(0, 40) : ''}`;
      const next = item.next_actions ? ` → ${item.next_actions.slice(0, 30)}` : '';
      return label + next;
    });
    renderWorkspaceList('[data-project-stage-defaults]', (data?.stage_defaults || []).filter(item => item.instructions || item.artifact_template), item => `${stageLabel(item.stage)} · custom`);
  }

  function questXpForTask(item) {
    const priority = Number(item?.priority || 2);
    if (priority >= 4) return 150;
    if (priority <= 1) return 25;
    return 80;
  }

  function renderQuestTaskRows(tasks) {
    const node = document.querySelector('[data-project-tasks]');
    if (!node) return;
    const rows = (tasks || []).slice(0, 8).map(item => {
      const xp = questXpForTask(item);
      const row = el('div', '', `quest-row ${item.status === 'done' ? 'done' : xp >= 150 ? 'boss' : xp <= 25 ? 'small' : 'main'}`);
      const check = el('span', '', 'quest-check' + (item.status === 'done' ? ' filled' : ''));
      row.append(check, el('span', item.title || 'task', 'quest-title'), el('span', item.status === 'done' ? 'done' : `+${xp}`, 'quest-xp'));
      return row;
    });
    if (!rows.length) {
      rows.push(
        questDemoRow('Helm UI mockup', '+80', 'main'),
        questDemoRow('School mini quest', '+25', 'small'),
        questDemoRow('Boss task', '+150', 'boss'),
        questDemoRow('Clean shell', 'done', 'done')
      );
    }
    node.replaceChildren(...rows);
  }

  function questDemoRow(title, xp, type) {
    const row = el('div', '', `quest-row ${type}`);
    row.append(el('span', '', 'quest-check' + (type === 'done' ? ' filled' : '')), el('span', title, 'quest-title'), el('span', xp, 'quest-xp'));
    return row;
  }

  function renderWorkspaceList(selector, items, labelFn) {
    if (selector === '[data-project-tasks]') return renderQuestTaskRows(items);
    const node = document.querySelector(selector);
    if (!node) return;
    const rows = (items || []).map(item => el('p', labelFn(item)));
    node.replaceChildren(...(rows.length ? rows : [el('p', '—')]));
  }

  function renderProjectGoals(goals) {
    const node = document.querySelector('[data-project-goals]');
    if (!node) return;
    const rows = (goals || []).map(goal => {
      const row = el('div', '', 'goal-row');
      row.append(el('strong', goal.title || 'goal'));
      const meta = [
        goal.horizon || 'outcome',
        goal.status || 'active',
        goal.vision_title ? `vision: ${goal.vision_title}` : '',
        goal.parent_goal_title ? `parent: ${goal.parent_goal_title}` : ''
      ].filter(Boolean).join(' · ');
      row.append(el('div', meta, 'goal-meta'));
      return row;
    });
    node.replaceChildren(...(rows.length ? rows : [el('p', '—')]));
  }

  async function createProjectGoalFromUi() {
    if (window.location.protocol === 'file:' || !activeProject) return;
    const input = document.querySelector('[data-new-goal-title]');
    const horizon = document.querySelector('[data-new-goal-horizon]')?.value || 'outcome';
    const title = (input?.value || '').trim();
    if (!title) return;
    await apiFetch(`/api/projects/${activeProject.id}/goals`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, horizon })
    });
    if (input) input.value = '';
    await refreshProjectWorkspace();
  }

  async function saveProjectContext() {
    if (window.location.protocol === 'file:' || !activeProject) return;
    const textarea = document.querySelector('[data-project-context]');
    const content = textarea?.value || '';
    await apiFetch(`/api/projects/${activeProject.id}/context`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content })
    });
    await refreshProjectWorkspace();
  }

  async function refreshMessages() {
    if (window.location.protocol === 'file:' || !activeChat) return renderChatMessages([]);
    const requestId = ++messageRefreshRequestId;
    const chatId = activeChat.id;
    let response;
    try {
      response = await apiFetch(`/api/chats/${chatId}/messages`);
    } catch (error) {
      if (requestId !== messageRefreshRequestId || !activeChat || activeChat.id !== chatId) return null;
      throw error;
    }
    if (requestId !== messageRefreshRequestId || !activeChat || activeChat.id !== chatId) return null;
    activeMessages = response.messages || [];
    renderChatMessages(activeMessages);
  }

  function syncComposerAvailability() {
    const input = document.querySelector('[data-prompt-input]');
    const button = document.querySelector('[data-send-run]');
    const canCompose = Boolean(activeProject);
    const isBusy = isSendingMessage || isCreatingChatForPrompt;
    if (input) {
      input.disabled = !canCompose || isBusy;
      input.placeholder = canCompose ? 'Napíš správu pre Helm...' : 'Najprv vytvor alebo otvor projekt...';
    }
    if (button) {
      button.disabled = !canCompose || isBusy;
      button.setAttribute('aria-disabled', String(button.disabled));
      // Send button animates while a POST is in flight or a run is active.
      const runBusy = ['queued', 'running'].includes(String(activeRun?.status || '').toLowerCase());
      button.classList.toggle('is-sending', Boolean(isBusy || runBusy));
    }
    const newChatButton = document.querySelector('[data-new-chat]');
    if (newChatButton) {
      newChatButton.disabled = isCreatingChatForPrompt;
      newChatButton.setAttribute('aria-disabled', String(isCreatingChatForPrompt));
    }
    document.querySelectorAll('.mode').forEach(modeButton => {
      if ('disabled' in modeButton) modeButton.disabled = isCreatingChatForPrompt;
      modeButton.setAttribute('aria-disabled', String(isCreatingChatForPrompt));
    });
  }

  function renderChatWelcome(note = '') {
    const welcome = document.querySelector('[data-chat-welcome]');
    const chatHead = document.querySelector('[data-chat-head]');
    const thread = document.querySelector('[data-chat-thread]');
    const copy = document.querySelector('[data-chat-welcome-copy]');
    if (welcome) welcome.hidden = false;
    if (chatHead) chatHead.hidden = true;
    if (thread) {
      thread.hidden = true;
      thread.replaceChildren();
    }
    if (copy) {
      copy.textContent = note || (activeChat
        ? 'Napíš správu a pokračuj v tomto chate.'
        : activeProject
          ? 'Napíš správu a Helm automaticky začne nový chat.'
          : 'Vytvor alebo otvor projekt, aby si mohol začať.');
    }
    syncComposerAvailability();
  }

  function renderChatMessages(messages = activeMessages, emptyText = '') {
    const thread = document.querySelector('[data-chat-thread]');
    if (!thread) return;
    const rows = (Array.isArray(messages) ? messages : []).map(message => renderMessageBubble(message));
    if (!rows.length && (!activeChat || !emptyText)) return renderChatWelcome(emptyText);

    const welcome = document.querySelector('[data-chat-welcome]');
    const chatHead = document.querySelector('[data-chat-head]');
    if (welcome) welcome.hidden = true;
    if (chatHead) chatHead.hidden = false;
    thread.hidden = false;
    if (!rows.length && emptyText) rows.push(renderMessageBubble({ role: 'assistant', content: emptyText }));
    thread.replaceChildren(...rows);
    scrollChatThreadAfterRender(thread);
    syncComposerAvailability();
  }

  function scrollChatThreadAfterRender(thread) {
    const latest = thread?.lastElementChild;
    if (!thread || !latest) return;
    const isAssistant = latest.classList.contains('assistant');
    const isTallAssistant = isAssistant && latest.scrollHeight > thread.clientHeight * 0.72;
    if (!isTallAssistant) {
      thread.scrollTop = thread.scrollHeight;
      return;
    }
    const threadTop = thread.getBoundingClientRect().top;
    const latestTop = latest.getBoundingClientRect().top;
    thread.scrollTop += latestTop - threadTop - 12;
  }

  function renderMessageBubble(message) {
    const role = message?.role === 'assistant' ? 'assistant' : 'user';
    const bubble = el('div', '', `msg ${role}`);
    const label = el('div', role === 'assistant' ? 'BOB' : 'FILIP', 'role');
    const content = String(message?.content || '');
    const body = el('div', '', 'msg-body');
    body.innerHTML = renderMarkdown(content);
    bubble.append(label, body);
    return bubble;
  }

  function renderMarkdown(text) {
    if (!text) return '';
    const escaped = text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
    return escaped
      .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
      .replace(/`([^`\n]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/\*([^*]+)\*/g, '<em>$1</em>')
      .replace(/^### (.+)$/gm, '<h4>$1</h4>')
      .replace(/^## (.+)$/gm, '<h3>$1</h3>')
      .replace(/^# (.+)$/gm, '<h2>$1</h2>')
      .replace(/^- (.+)$/gm, '<li>$1</li>')
      .replace(/(<li>.*<\/li>\n?)+/g, match => `<ul>${match}</ul>`)
      .replace(/\n/g, '<br>');
  }

  function renderTypingBubble(text = 'Bob píše…') {
    renderChatMessages([
      ...activeMessages,
      { role: 'assistant', content: text, created_at: '', pending: true }
    ]);
    const latest = document.querySelector('.msg.assistant:last-child > div:not(.role)');
    if (latest) latest.classList.add('typing');
  }

  function appendLocalMessage(role, content) {
    messageRefreshRequestId += 1;
    activeMessages = [...activeMessages, { role, content, created_at: new Date().toISOString() }];
    renderChatMessages(activeMessages);
  }

  function handleSlashCommand(prompt) {
    const text = String(prompt || '').trim();
    if (!text.startsWith('/')) return false;
    const [rawCommand, ...args] = text.slice(1).split(/\s+/);
    const command = (rawCommand || '').toLowerCase();
    const reply = message => {
      activeMessages = [...activeMessages, { role: 'assistant', content: message, created_at: new Date().toISOString() }];
      renderChatMessages(activeMessages);
    };

    switch (command) {
      case 'clear':
        activeMessages = [];
        renderChatMessages([], 'Chat view vyčistený lokálne. Server história ostáva nezmazaná.');
        return true;
      case 'help':
      case 'commands':
        reply(`Dostupné lokálne commandy:\n${CHAT_COMMANDS.join('\n')}`);
        return true;
      case 'tasks':
      case 'map':
      case 'chat':
        setWorkspaceView(command);
        reply(`Prepnuté na ${command.toUpperCase()} tab.`);
        return true;
      case 'theme': {
        const requested = (args[0] || '').toLowerCase();
        const nextTheme = requested === 'rpg' || requested === 'helm-rpg'
          ? 'helm-rpg'
          : requested === 'default' || requested === 'helm-default'
            ? 'helm-default'
            : currentThemeId === 'helm-rpg' ? 'helm-default' : 'helm-rpg';
        updateTheme(nextTheme).catch(error => renderNoActiveRun(error.message || 'Theme command zlyhal.'));
        reply(`Theme prepnutý na ${nextTheme === 'helm-rpg' ? 'Helm RPG' : 'Helm Default'}.`);
        return true;
      }
      default:
        reply(`Neznámy command /${command || ''}. Skús /help.`);
        return true;
    }
  }

  function renderNoActiveRun(message = 'Žiadny aktívny run pre vybraný chat.') {
    activeRun = null; activeArtifacts = []; activeRunStages = [];
    activeRunAttention = { needsAttention: false, reason: '', details: {} };
    activeRunUsage = null;
    activeTeamWorkflows = []; selectedArtifact = null;
    renderRunEvents([]); renderProgressPanel([], null);
  }
  function el(tag, text = '', className = '') {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.textContent = text;
    return node;
  }

  function stageLabel(stage) {
    const labels = { input: 'Input', plan: 'Plan', execute: 'Execute', review: 'Review', final_output: 'Final output' };
    return labels[stage] || stage || 'Stage';
  }

  function isRuntimeTerminalStatus(run) {
    const status = String(run?.status || '').toLowerCase();
    return ['review', 'completed', 'failed', 'cancelled', 'canceled', 'approved', 'denied'].includes(status);
  }

  function formatElapsed(ms) {
    const total = Math.max(0, Math.floor(ms / 1000));
    const minutes = Math.floor(total / 60);
    const seconds = String(total % 60).padStart(2, '0');
    return minutes ? `${minutes}:${seconds}` : `${total}s`;
  }

  function stopRuntimePolling() {
    if (runtimePollTimer) clearInterval(runtimePollTimer);
    runtimePollTimer = null;
    runtimePollRunId = null;
    runtimePollStartedAt = 0;
  }

  function startRuntimePolling(runId) {
    stopRuntimePolling();
    runtimePollRunId = runId;
    runtimePollStartedAt = Date.now();

    const tick = async () => {
      if (!activeRun || activeRun.id !== runId) {
        stopRuntimePolling();
        return;
      }
      const elapsed = formatElapsed(Date.now() - runtimePollStartedAt);
      try {
        const run = await refreshLatestRun();
        await refreshMessages().catch(() => {});
        if (run && isRuntimeTerminalStatus(run)) {
          stopRuntimePolling();
          await refreshMessages().catch(() => {});
          await refreshProjectWorkspace().catch(() => {});
          await refreshContextMeter().catch(() => {});
        }
      } catch (error) {
      }
    };

    tick();
    runtimePollTimer = setInterval(tick, 2000);
  }

  async function refreshLatestRun() {
    if (window.location.protocol === 'file:' || !activeChat) return renderNoActiveRun();
    const chatId = activeChat.id;
    const latest = await apiFetch(`/api/chats/${chatId}/runs/latest`);
    if (!activeChat || activeChat.id !== chatId) return;
    if (!latest.run) { renderNoActiveRun(); return null; }
    try {
      const stageResponse = await apiFetch(`/api/runs/${latest.run.id}/stages`);
      activeRunStages = stageResponse.stages || [];
      if (stageResponse.run) latest.run = stageResponse.run;
      activeRunAttention = {
        needsAttention: Boolean(stageResponse.needs_attention),
        reason: String(stageResponse.attention_reason || ''),
        details: stageResponse.attention_details || {},
      };
      activeRunUsage = stageResponse.usage || null; // C6 token spend
    } catch (_) {}
    if (!activeChat || activeChat.id !== chatId) return null;
    try {
      const eventResponse = await apiFetch(`/api/runs/${latest.run.id}/events`);
      if (!activeChat || activeChat.id !== chatId) return null;
      renderRunEvents(eventResponse.events || [], latest.run);
    } catch (_) {
      if (!activeChat || activeChat.id !== chatId) return null;
      renderRunEvents([], latest.run);
    }
    if (!activeChat || activeChat.id !== chatId) return null;
    activeRun = latest.run;
    refreshTelegramSyncPanel().catch(() => {});
    const liveStatus = String(latest.run.status || '');
    if (liveStatus === 'running' || liveStatus === 'queued') { startLiveProgressPolling(); }
    else { stopLiveProgressPolling(); }
    return latest.run;
  }
  function renderRunEvents(events, run = null) {
    const useDemo = new URLSearchParams(window.location.search).has('consoleDemo');
    const rawEvents = useDemo ? DEMO_CONSOLE_EVENTS : (Array.isArray(events) ? events : []);
    const normalized = rawEvents.map(event => ({
      ...event, payload: event?.payload || safeParsePayload(event?.payload_json)
    }));
    const displayRun = useDemo ? { id: 'demo', status: 'completed', mode: 'SOLO+CRITIC', prompt: 'Session health protocol' } : run;
    lastConsoleEvents = normalized; lastConsoleRun = displayRun;
    renderHeaderStatus(normalized, displayRun);
    renderToolbox(normalized, displayRun);
    renderProgressPanel(normalized, displayRun);
    applyConsoleMode();
  }
  function applyConsoleMode() {
    const mode = consoleMode === 'expert' ? 'expert' : 'basic';
    const panel = document.querySelector('[data-agent-console]');
    if (panel) {
      panel.classList.toggle('is-console-basic', mode === 'basic');
      panel.classList.toggle('is-console-expert', mode === 'expert');
    }
    document.querySelectorAll('[data-console-mode]').forEach(button => {
      const active = button.dataset.consoleMode === mode;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    document.querySelectorAll('[data-console-basic-only]').forEach(node => node.classList.toggle('is-hidden', mode !== 'basic'));
    document.querySelectorAll('[data-console-expert-only]').forEach(node => node.classList.toggle('is-hidden', mode !== 'expert'));
    applyConsoleActivityTab();
  }
  const ACTIVITY_TABS = ['tools', 'actions', 'terminal', 'thinking', 'diff'];
  const ACTIVITY_TAB_TITLES = { tools: 'Tools', actions: 'Actions', terminal: 'Terminal', thinking: 'Thinking', diff: 'Diff' };

  function normalizeActivityTab(tab) {
    return ACTIVITY_TABS.includes(tab) ? tab : 'tools';
  }

  function applyConsoleActivityTab() {
    consoleActivityTab = normalizeActivityTab(consoleActivityTab);
    document.querySelectorAll('[data-console-activity-tab]').forEach(button => {
      const active = button.dataset.consoleActivityTab === consoleActivityTab;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    const title = document.querySelector('[data-activity-title]');
    if (title) title.textContent = ACTIVITY_TAB_TITLES[consoleActivityTab] || 'Tools';
    const isTerminal = consoleActivityTab === 'terminal';
    const isDiff = consoleActivityTab === 'diff';
    const feed = document.querySelector('[data-activity-feed]');
    const terminal = document.querySelector('[data-terminal-output]');
    if (feed) feed.hidden = isTerminal || isDiff;
    if (terminal) terminal.hidden = !isTerminal;
    if (isTerminal) { setupTerminalScrollTracking(); attachTerminalSessionEvents(); refreshTerminalOutput().catch(() => {}); }
    if (isDiff) { refreshDiffOutput().catch(() => {}); }
    syncTerminalPolling();
  }
  document.addEventListener('click', async event => {
    const revertBtn = event.target.closest('[data-revert-file]');
    if (revertBtn && activeRun) {
      const path = revertBtn.dataset.revertFile;
      if (window.confirm(`Vrátiť IBA súbor ${path} na HEAD?\nOstatné súbory a commity ostanú nedotknuté.`)) {
        revertBtn.disabled = true;
        try {
          const res = await fetch(`/api/runs/${encodeURIComponent(activeRun.id)}/revert-file`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path }),
          });
          if (!res.ok) {
            const detail = await res.json().catch(() => ({}));
            window.alert(`Revert zlyhal: ${detail.detail || res.status}`);
          }
        } finally {
          revertBtn.disabled = false;
          refreshDiffOutput().catch(() => {});
          renderFolderTree(null, activeProject?.id).catch(() => {});
        }
      }
      return;
    }

    const btn = event.target.closest('[data-run-undo]');
    if (!btn) return;
    const runId = btn.dataset.runUndo;
    btn.disabled = true;
    try {
      const res = await fetch(`/api/runs/${encodeURIComponent(runId)}/undo`, { method: 'POST' });
      if (!res.ok) throw new Error(await res.text());
      await refreshDiffOutput();
    } catch (error) {
      btn.textContent = `Undo zlyhal: ${String(error.message || error).slice(0, 80)}`;
    }
  });
  function setConsoleActivityTab(tab) {
    consoleActivityTab = normalizeActivityTab(tab);
    selectedConsoleEventKey = '';
    localStorage.setItem('helm-console-activity-tab', consoleActivityTab);
    renderRunEvents(lastConsoleEvents, lastConsoleRun);
    applyConsoleActivityTab();
  }

  // ── M18b/M24: terminal tail ──────────────────────────────────────────
  let terminalPollTimer = null;
  let terminalUserScrolled = false;

  function renderTerminalOutput(data) {
    const target = document.querySelector('[data-terminal-output]');
    if (!target) return;
    const output = (data && data.output) || '';
    const stderr = (data && data.stderr_tail) || '';
    const status = (data && data.status) || '';

    // Build output: stdout first, then stderr (if any), then status line
    let content = '';
    if (!output.trim() && !stderr.trim()) {
      content = status === 'running' ? 'Run beží, ziatil bez výstupu…' : 'Žiadny runtime výstup.';
    } else {
      const meta = data && data.truncated
        ? `— posledných ${data.line_count} z ${data.total_lines} riadkov —\n`
        : '';
      content = meta + output;
      if (stderr.trim()) {
        content += `\n── stderr ──\n${stderr}`;
      }
      // Status line for completed/failed runs
      if (status && status !== 'running' && status !== 'queued') {
        content += `\n── run ${status} ──`;
      }
    }

    target.textContent = content;

    // Auto-scroll to bottom unless user scrolled up
    if (!terminalUserScrolled) {
      target.scrollTop = target.scrollHeight;
    }

    // Update line count badge
    const count = document.querySelector('[data-terminal-tab-count]');
    if (count) {
      const total = (data && data.total_lines) || 0;
      const errCount = (data && data.stderr_lines) || 0;
      count.textContent = errCount ? `${total} +${errCount}err` : String(total);
    }

    // Update polling indicator
    const tab = document.querySelector('[data-console-activity-tab="terminal"]');
    if (tab) {
      const isPolling = terminalPollTimer !== null;
      tab.classList.toggle('is-polling', isPolling);
    }
  }

  // Track user scroll to pause auto-scroll
  function setupTerminalScrollTracking() {
    const target = document.querySelector('[data-terminal-output]');
    if (!target || target.dataset.scrollTracked) return;
    target.dataset.scrollTracked = '1';
    target.addEventListener('scroll', () => {
      const atBottom = target.scrollHeight - target.scrollTop - target.clientHeight < 40;
      terminalUserScrolled = !atBottom;
    });
  }

  async function refreshTerminalOutput() {
    const run = lastConsoleRun;
    if (!run || !run.id) {
      renderTerminalOutput(null);
      return;
    }
    try {
      renderTerminalOutput(await apiFetch(`/api/runs/${run.id}/terminal?lines=200`));
    } catch (error) {
      renderTerminalOutput(null);
    }
  }

  function syncTerminalPolling() {
    const shouldPoll = consoleActivityTab === 'terminal'
      && lastConsoleRun
      && ['running', 'queued'].includes(lastConsoleRun.status);
    if (shouldPoll && !terminalPollTimer) {
      terminalPollTimer = setInterval(() => refreshTerminalOutput().catch(() => {}), 2000);
      terminalUserScrolled = false; // reset on (re)start
    } else if (!shouldPoll && terminalPollTimer) {
      clearInterval(terminalPollTimer);
      terminalPollTimer = null;
    }
    // Update indicator
    const tab = document.querySelector('[data-console-activity-tab="terminal"]');
    if (tab) tab.classList.toggle('is-polling', shouldPoll);
  }

  // ── P1.8: interactive sandbox shell ─────────────────────────────────────
  let terminalSessionId = null;
  let terminalSocket = null;
  let terminalSessionAutoScroll = true;

  function terminalSessionOut() { return document.querySelector('[data-terminal-session-out]'); }

  // The session view is a plain <pre>, not an xterm renderer: strip ANSI/CSI
  // escape sequences (bracketed paste markers, colors, cursor moves) so they
  // don't render as noise. Real rendering would need a terminal emulator.
  const ANSI_ESCAPE_RE = /[\u001B\u009B][[\]()#;?]*(?:(?:(?:[a-zA-Z\d]*(?:;[-a-zA-Z\d/#&.:=?%@~_]+)*)?\u0007)|(?:(?:\d{1,4}(?:;\d{0,4})*)?[\dA-PR-TZcf-nq-uy=><~]))/g;

  function writeTerminalSessionLine(text) {
    const out = terminalSessionOut();
    if (!out) return;
    out.append(document.createTextNode(String(text).replace(ANSI_ESCAPE_RE, '')));
    if (terminalSessionAutoScroll) out.scrollTop = out.scrollHeight;
  }

  function setTerminalSessionRunning(running) {
    const startButton = document.querySelector('[data-terminal-start]');
    const stopButton = document.querySelector('[data-terminal-stop]');
    const form = document.querySelector('[data-terminal-session-form]');
    const out = terminalSessionOut();
    if (startButton) startButton.classList.toggle('is-hidden', running);
    if (stopButton) stopButton.classList.toggle('is-hidden', !running);
    if (form) form.hidden = !running;
    if (out) out.hidden = false;
    if (running) document.querySelector('[data-terminal-session-input]')?.focus();
  }

  function closeTerminalSocket() {
    if (terminalSocket) {
      try { terminalSocket.close(); } catch (_) {}
      terminalSocket = null;
    }
  }

  function attachTerminalSessionEvents() {
    const live = document.querySelector('[data-terminal-live]');
    if (!live || live.dataset.wired) return;
    live.dataset.wired = '1';
    const out = terminalSessionOut();
    if (out) {
      out.addEventListener('scroll', () => {
        terminalSessionAutoScroll = out.scrollHeight - out.scrollTop - out.clientHeight < 40;
      });
    }
    document.querySelector('[data-terminal-start]')?.addEventListener('click', startTerminalSession);
    document.querySelector('[data-terminal-stop]')?.addEventListener('click', stopTerminalSession);
    const form = document.querySelector('[data-terminal-session-form]');
    const input = document.querySelector('[data-terminal-session-input]');
    if (form && input) {
      form.addEventListener('submit', event => {
        event.preventDefault();
        if (terminalSocket && terminalSocket.readyState === WebSocket.OPEN) {
          terminalSocket.send(input.value + '\n');
          input.value = '';
        }
      });
      input.addEventListener('keydown', event => {
        if (event.key === 'c' && event.ctrlKey && terminalSocket && terminalSocket.readyState === WebSocket.OPEN) {
          event.preventDefault();
          terminalSocket.send('\x03');
        }
      });
    }
    // Launcher state (container is in the left panel, always visible)
    if (!terminalSessionId) {
      setTerminalSessionRunning(false);
      const out2 = terminalSessionOut();
      if (out2) out2.hidden = false;
      if (out2 && !out2.textContent) out2.textContent = 'Shell nie je spustený. Klikni „Spustiť shell" (sandbox, network off).';
    } else {
      setTerminalSessionRunning(true);
    }
  }

  async function startTerminalSession() {
    const out = terminalSessionOut();
    if (terminalSessionId) return;
    if (!activeProject) {
      if (out) out.hidden = false, out.textContent = 'Najprv vyber projekt — shell sa spúšťa v jeho source roote.\n';
      return;
    }
    if (out) { out.hidden = false; out.textContent = 'Spúšťam sandbox shell…\n'; }
    try {
      const data = await apiFetch(`/api/projects/${activeProject.id}/terminal/sessions`, { method: 'POST' });
      terminalSessionId = data.session_id;
      if (out) out.textContent = `Sandbox shell — session ${data.session_id}\ncwd: ${data.cwd}\n\n`;
      setTerminalSessionRunning(true);
      const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
      terminalSocket = new WebSocket(`${proto}//${location.host}/api/terminal/sessions/${terminalSessionId}`);
      terminalSocket.onmessage = event => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'sync' || msg.type === 'out') writeTerminalSessionLine(msg.data || '');
          if (msg.type === 'exit') writeTerminalSessionLine('\n[shell ukončený]\n');
        } catch (_) {}
      };
      terminalSocket.onclose = () => {
        if (terminalSessionId) writeTerminalSessionLine('\n[spojenie so shellom prerušené]\n');
        terminalSessionId = null;
        closeTerminalSocket();
        setTerminalSessionRunning(false);
      };
      terminalSocket.onerror = () => { /* onclose handles state */ };
    } catch (error) {
      terminalSessionId = null;
      if (out) out.textContent = `Shell sa nepodarilo spustiť.\n${error.message || 'API error'}\n`;
      setTerminalSessionRunning(false);
    }
  }

  async function stopTerminalSession() {
    const id = terminalSessionId;
    terminalSessionId = null;
    closeTerminalSocket();
    setTerminalSessionRunning(false);
    const out = terminalSessionOut();
    if (out) out.textContent = 'Shell zastavený.\n';
    if (id) { try { await apiFetch(`/api/terminal/sessions/${id}/stop`, { method: 'POST' }); } catch (_) {} }
  }

  function closeActivityDetail() {
    selectedConsoleEventKey = '';
    renderToolbox(lastConsoleEvents, lastConsoleRun);
  }

  function setConsoleMode(mode) {
    // Basic mode removed: console is permanently Expert. Mode customization
    // (which tabs/sections show) will be a Settings toggle later.
    consoleMode = 'expert';
    applyConsoleMode();
  }

  function renderToolbox(events, run) {
    const toolbox = document.querySelector('[data-toolbox]');
    const feed = document.querySelector('[data-activity-feed]');
    const count = document.querySelector('[data-tool-count]');
    if (!toolbox || !feed) return;
    applyConsoleActivityTab();
    const toolEvents = events.filter(isToolCallEvent);
    const actionEvents = events.filter(isActionishEvent);
    const thinkingEvents = events.filter(isThinkingEvent);
    const visibleEvents = consoleActivityTab === 'tools' ? toolEvents
      : consoleActivityTab === 'actions' ? actionEvents
      : consoleActivityTab === 'thinking' ? thinkingEvents : [];
    const groups = groupToolEvents(visibleEvents).slice(consoleMode === 'expert' ? -40 : -8);
    const toolsCount = document.querySelector('[data-tools-tab-count]');
    const actionsCount = document.querySelector('[data-actions-tab-count]');
    const thinkingCount = document.querySelector('[data-thinking-tab-count]');
    if (toolsCount) toolsCount.textContent = String(toolEvents.length);
    if (actionsCount) actionsCount.textContent = String(actionEvents.length);
    if (thinkingCount) thinkingCount.textContent = String(thinkingEvents.length);
    if (count) count.textContent = String(visibleEvents.length);
    if (!groups.length) {
      const row = el('button', '', 'activity-row'); row.type = 'button';
      row.append(el('span', '·', 'activity-icon'), el('span', 'idle', 'activity-name'),
        el('span', consoleActivityTab === 'thinking' ? 'no thinking events' : (consoleActivityTab === 'tools' ? 'no tool events' : 'no action events'), 'activity-target'),
        el('span', '—', 'activity-count'));
      feed.replaceChildren(row); return;
    }
    const selected = groups.find(group => group.key === selectedConsoleEventKey) || null;
    const rows = groups.map(group => {
      const event = group.events[group.events.length - 1];
      const key = group.key;
      const item = el('div', '', 'activity-item');
      const row = el('button', '', 'activity-row' + (selectedConsoleEventKey === key ? ' is-active' : ''));
      row.type = 'button'; row.dataset.eventKey = key;
      row.append(el('span', group.icon, 'activity-icon'), el('span', group.name, 'activity-name'),
        el('span', group.target, 'activity-target'),
        el('span', group.count > 1 ? `×${group.count}` : eventTag(event, run), 'activity-count'));
      row.title = `${group.name}: ${group.target}`;
      row.addEventListener('click', () => {
        selectedConsoleEventKey = selectedConsoleEventKey === key ? '' : key;
        renderToolbox(events, run);
      });
      item.append(row);
      if (selectedConsoleEventKey === key) {
        item.append(el('code', eventDetailText(event, group), 'activity-inline-detail'));
      }
      return item;
    });
    feed.replaceChildren(...rows);
  }

  function renderHeaderStatus(events, run) {
    const tools = events.filter(isToolCallEvent).length;
    const actions = events.filter(isActionishEvent).length;
    const status = normalizedRunStatus(run, events);
    const running = ['queued', 'running'].includes(String(run?.status || '').toLowerCase());
    const dot = document.querySelector('[data-console-status-dot]');
    if (dot) dot.className = `status-dot ${status.className}`;
    const subline = document.querySelector('[data-console-subline]');
    if (subline) {
      const runtimePart = runtimePollRunId === run?.id ? ` · ${formatElapsed(Date.now() - runtimePollStartedAt)}` : '';
      subline.textContent = `${status.label}${runtimePart} · ${tools} tools · ${actions} actions`;
    }
    const stopBtn = document.querySelector('[data-stop-run]');
    if (stopBtn) stopBtn.classList.toggle('is-hidden', !running);
    // Keep the Send button spinner in sync with live run status transitions.
    const sendBtn = document.querySelector('[data-send-run]');
    if (sendBtn) sendBtn.classList.toggle('is-sending', running || Boolean(isSendingMessage));
  }

  function renderProgressPanel(events, run) {
    const badge = document.querySelector('[data-progress-badge]');
    const stageEl = document.querySelector('[data-stage-progress]');
    const box = document.querySelector('[data-progress-box]');
    if (!badge || !box) return;
    if (!run) {
      badge.textContent = 'idle'; badge.classList.remove('is-running');
      if (stageEl) stageEl.innerHTML = '';
      const holder = document.querySelector('[data-plan-checklist]');
      if (holder) { holder.hidden = true; holder.replaceChildren(); }
      box.textContent = 'Zatiaľ žiadny bežiaci run.';
      return;
    }
    const status = String(run.status || 'idle');
    const running = status === 'running' || status === 'queued';
    badge.textContent = `${status} · ${events.filter(isToolCallEvent).length} tools`;
    badge.classList.toggle('is-running', running);
    if (stageEl) {
      const stages = ['input', 'plan', 'execute', 'review', 'output'];
      const labels = { input: 'Input', plan: 'Plan', execute: 'Run', review: 'Check', output: 'Done' };
      const currentIdx = stages.indexOf(run.current_stage || 'input');
      stageEl.replaceChildren(...stages.map((stage, i) => {
        const step = document.createElement('span');
        step.className = 'stage-step';
        step.textContent = labels[stage] || stage;
        if (i < currentIdx || status === 'completed') step.classList.add('done');
        else if (i === currentIdx) step.classList.add(running ? 'active' : 'done');
        else step.classList.add('pending');
        return step;
      }));
    }
    const tail = String(run.stdout_tail || '').trim();
    const resultEvents = events.filter(isResultEvent).slice(-3);
    const lines = [];
    if (tail) lines.push(tail);
    resultEvents.forEach(e => lines.push(`✓ ${eventTitle(e.type)}`));
    // Fire and forget, but never let one failed poll hide the plan: a transient
    // fetch error keeps the last rendered checklist on screen.
    refreshPlanChecklist(run).catch(() => {});
    if (!running) { renderRunCompletionCard(run, box, lines.join('\n')); return; }
    box.textContent = lines.join('\n') || 'Run beží, zatiaľ bez výstupu…';
  }

  // C3: plan.md rendered as a live checklist in the console progress box.
  // The run ticks `- [x]` in plan.md as it works; we re-read on every
  // refreshLatestRun (2.5 s while running), guarded by run id + isConnected.
  async function refreshPlanChecklist(run) {
    const holder = document.querySelector('[data-plan-checklist]');
    const runId = run?.id;
    if (!holder || !runId) return;
    if (window.location.protocol === 'file:') { holder.hidden = true; return; }
    let planText = ''; // 404 = run bez plan.md → skryjeme; sieťová chyba nič nemení
    try {
      const response = await fetch(`/api/runs/${runId}/artifacts/plan.md`, { cache: 'no-store' });
      if (response.ok) planText = String((await response.json())?.content || '');
      else planText = ''; // legacy run without plan.md
    } catch (_) { return; } // transient fetch error: keep the last rendered checklist
    if (!activeRun || activeRun.id !== runId || !holder.isConnected) return;
    holder.dataset.runId = String(runId);
    const items = parsePlanChecklist(planText);
    if (!items.length) { holder.hidden = true; holder.replaceChildren(); return; }
    holder.hidden = false;
    const done = items.filter(item => item.done).length;
    const frag = document.createDocumentFragment();
    const title = document.createElement('div');
    title.className = 'plan-checklist-title';
    title.textContent = `Plán ${done}/${items.length}`;
    frag.appendChild(title);
    for (const item of items) {
      const row = document.createElement('div');
      row.className = 'plan-checklist-item' + (item.done ? ' is-done' : '');
      const mark = document.createElement('span');
      mark.className = 'plan-checklist-mark';
      mark.textContent = item.done ? '✓' : '○';
      mark.setAttribute('aria-hidden', 'true');
      const label = document.createElement('span');
      label.className = 'plan-checklist-label';
      label.textContent = item.label;
      row.append(mark, label);
      frag.appendChild(row);
    }
    holder.replaceChildren(frag);
  }

  // Markdown checkbox lines ("- [ ] item" / "- [x] item"), ignoring headings
  // and prose so a seeded instruction line never renders as a task.
  function parsePlanChecklist(text) {
    const items = [];
    for (const line of String(text || '').split('\n')) {
      const match = /^\s*[-*]\s+\[( |x|X)\]\s+(.+)$/.exec(line);
      if (!match) continue;
      items.push({ done: match[1] !== ' ', label: match[2].trim().slice(0, 160) });
      if (items.length >= 40) break;
    }
    return items;
  }

  // G3: first-class completion card — status, error, tests, changed files.
  async function renderRunCompletionCard(run, box, fallbackText) {
    const runId = run?.id;
    if (!runId) { box.textContent = fallbackText; return; }
    const failed = ['failed', 'error', 'cancelled'].includes(String(run.status));
    let summary = null;
    try { summary = await apiFetch(`/api/runs/${runId}/summary`); } catch (_) { /* legacy run */ }
    if (!activeRun || activeRun.id !== runId || !box.isConnected) return;
    const rows = [];
    rows.push(`<span class="run-card-status ${failed ? 'is-failed' : 'is-ok'}">${failed ? '✗' : '✓'} ${escapeHtml(String(run.status))}</span>`);
    if (run.error) rows.push(`<div class="run-card-row"><b>Chyba:</b> ${escapeHtml(String(run.error)).slice(0, 300)}</div>`);
    // C1: review-gate evidence — why this run waits, with names attached.
    const attention = activeRunAttention || { needsAttention: false, reason: '', details: {} };
    if (attention.needsAttention) {
      const d = attention.details || {};
      rows.push(`<div class="run-card-row run-card-attention"><b>Gate:</b> ${escapeHtml(String(attention.reason)).slice(0, 300)}</div>`);
      if (Array.isArray(d.failing_tests) && d.failing_tests.length) {
        rows.push(`<div class="run-card-row run-card-evidence"><b>Zlyhali:</b> ${escapeHtml(d.failing_tests.map(t => String(t).split('::').pop()).join(', ')).slice(0, 300)}</div>`);
      }
      if (Array.isArray(d.changed_files) && d.changed_files.length) {
        rows.push(`<div class="run-card-row run-card-evidence"><b>Zmenené:</b> ${escapeHtml(d.changed_files.join(', ')).slice(0, 300)}</div>`);
      }
    }
    // C6: real token spend for THIS run (usage from /stages; fail-soft).
    // cost is shown ONLY when Hermes priced the session — no invented $.
    const usage = activeRunUsage;
    if (usage) {
      const fmt = n => String(Number(n) >= 1000 ? `${(Number(n) / 1000).toFixed(1)}k` : Number(n));
      let tokens = `in ${fmt(usage.input_tokens)} · out ${fmt(usage.output_tokens)}`;
      if (usage.cache_read_tokens) tokens += ` · cache ${fmt(usage.cache_read_tokens)}`;
      if (usage.cost_known && typeof usage.cost_usd === 'number') {
        tokens += ` · $${usage.cost_usd.toFixed(4)}`;
      }
      rows.push(`<div class="run-card-row run-card-evidence" title="Tokeny použité týmto runom${usage.model ? ` · model ${escapeHtml(String(usage.model))}` : ''}"><b>Tokeny:</b> ${escapeHtml(tokens)}</div>`);
    }
    if (summary?.tests) rows.push(`<div class="run-card-row"><b>Testy:</b> ${escapeHtml(String(summary.tests)).slice(0, 400)}</div>`);
    if (summary?.changes) rows.push(`<div class="run-card-row"><b>Zmeny:</b> ${escapeHtml(String(summary.changes)).slice(0, 400)}</div>`);
    if (summary?.summary) rows.push(`<div class="run-card-row run-card-summary">${escapeHtml(String(summary.summary)).slice(0, 600)}</div>`);
    const canApprove = String(run.status) === 'review';
    const actions = [`<button type="button" class="mini-action" data-run-card-diff="${Number(runId)}">Diff ▸</button>`];
    if (canApprove) actions.push(`<button type="button" class="mini-action" data-run-card-approve="${Number(runId)}">Schváliť</button>`);
    rows.push(`<div class="run-card-actions">${actions.join('')}</div>`);
    box.innerHTML = `<div class="run-card">${rows.join('')}</div>`;
    box.querySelector('[data-run-card-diff]')?.addEventListener('click', () => setConsoleActivityTab('diff'));
    box.querySelector('[data-run-card-approve]')?.addEventListener('click', async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        await apiFetch(`/api/runs/${Number(runId)}/approve`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ note: 'approved from run card' }),
        });
        await refreshLatestRun();
      } catch (_) {
        button.disabled = false;
      }
    });
  }

  async function refreshDiffOutput() {
    const feed = document.querySelector('[data-activity-feed]');
    if (!feed) return;
    if (window.location.protocol === 'file:' || !activeRun) {
      feed.innerHTML = '<div class="diff-empty">Žiadny aktívny run.</div>';
      return;
    }
    try {
      const data = await apiFetch(`/api/runs/${activeRun.id}/diff`);
      const files = Array.isArray(data.files) ? data.files : [];
      if (!data.available) { feed.innerHTML = '<div class="diff-empty">Git diff nie je dostupný.</div>'; return; }
      if (!files.length) { feed.innerHTML = '<div class="diff-empty">Žiadne zmeny v repo.</div>'; return; }
      feed.innerHTML = files.slice(0, 40).map(f => {
        const patchText = String(f.patch || '');
        const lines = patchText ? patchText.split('\n').map(line => {
          const cls = line.startsWith('+++') || line.startsWith('---') ? 'diff-line--meta'
            : line.startsWith('@@') ? 'diff-line--hunk'
            : line.startsWith('+') ? 'diff-line--add'
            : line.startsWith('-') ? 'diff-line--del' : 'diff-line--ctx';
          return `<div class="diff-line ${cls}">${escapeHtml(line) || ' '}</div>`;
        }).join('') : '';
        const body = lines
          ? `<details class="diff-body"><summary>zobraziť diff</summary><div class="diff-lines">${lines}</div></details>`
          : '';
        return `<div class="diff-file"><div class="diff-row"><span class="diff-path">${escapeHtml(f.path)}</span>` +
          `<span class="diff-added">+${Number(f.added) || 0}</span>` +
          `<span class="diff-removed">−${Number(f.removed) || 0}</span>` +
          `<button class="diff-file-revert" type="button" data-revert-file="${escapeHtml(f.path)}" title="Vrátiť IBA tento súbor na HEAD">↺</button></div>${body}</div>`;
      }).join('') +
      (activeRun?.id ? `<div class="diff-undo-row"><button class="diff-undo-btn" type="button" data-run-undo="${Number(activeRun.id)}">↩ Undo run</button></div>` : '');
    } catch (error) {
      feed.innerHTML = `<div class="diff-empty">Diff zlyhal: ${escapeHtml(error.message || 'error')}</div>`;
    }
  }
  function groupToolEvents(events) {
    const grouped = [];
    const byKey = new Map();
    events.forEach(event => {
      const payload = event?.payload || {};
      const name = toolName(event);
      const target = toolTarget(event);
      const key = `${name}::${target}`;
      if (!byKey.has(key)) {
        const group = { key, name, target, icon: toolIcon(event), count: 0, events: [] };
        byKey.set(key, group);
        grouped.push(group);
      }
      const group = byKey.get(key);
      group.count += Number(payload.count || 1);
      group.events.push(event);
    });
    return grouped;
  }

  function eventDetailText(event, group = null) {
    if (!event) return 'Žiadny vybraný action detail.';
    const payload = event.payload || {};
    return [
      `type: ${event.type || 'event'}`,
      group ? `group: ${group.name}` : '',
      group ? `target: ${group.target}` : payloadDetail(event),
      group && group.count > 1 ? `count: ×${group.count}` : '',
      eventTime(event) ? `time: ${eventTime(event)}` : '',
      payload.status ? `status: ${payload.status}` : '',
      payload.command ? `command: ${payload.command}` : '',
      payload.path ? `path: ${payload.path}` : '',
    ].filter(Boolean).join('\n');
  }

  function stepBody(title, detail) {
    const body = el('div');
    body.append(el('h4', title), el('p', detail || 'bez detailu'));
    return body;
  }

  function safeParsePayload(payloadJson) {
    if (!payloadJson) return {};
    if (typeof payloadJson === 'object') return payloadJson;
    try {
      const parsed = JSON.parse(payloadJson);
      return parsed && typeof parsed === 'object' ? parsed : { value: String(parsed) };
    } catch (_) {
      return { raw: String(payloadJson) };
    }
  }

  function eventTitle(type) {
    const titles = {
      thought_summary: 'Thinking summary',
      reasoning_summary: 'Reasoning summary',
      plan_note: 'Plan note',
      tool_call: 'Tool call',
      verification: 'Verification',
      result: 'Result',
      run_created: 'Run vytvorený',
      safety_note: 'Safety policy',
      artifacts_initialized: 'Artifacts pripravené',
      artifact_updated: 'Artifact uložený',
      approved: 'Review approved',
      rerun_stage_requested: 'Rerun stage',
      stage_started: 'Stage spustený',
      stage_advanced: 'Stage posunutý',
      runtime_started: 'Bob runtime spustený',
      runtime_completed: 'Bob runtime dokončený',
      runtime_failed: 'Bob runtime zlyhal',
      runtime_contract_loaded: 'Runtime contract loaded',
      run_contract_initialized: 'Run contract initialized',
      workflow_policy_loaded: 'Workflow policy loaded',
      team_workflow_created: 'TEAM workflow created',
      team_workflow_template_initialized: 'TEAM workflow initialized',
      team_workflow_step_created: 'TEAM step created',
      team_workflow_step_updated: 'TEAM step updated',
      team_agent_task_updated: 'Agent task updated',
      tool_activity: 'Tool activity',
      safety_policy_disabled: 'Safety vypnutá',
      run_finalized: 'Run finalizovaný'
    };
    return titles[type] || String(type || 'Event');
  }

  function payloadDetail(event) {
    const payload = event?.payload || {};
    if (isThinkingEvent(event)) return payload.message || payload.summary || payload.note || 'thinking update';
    if (event?.type === 'tool_call' || event?.type === 'tool_activity') return [payload.tool || payload.name, payload.summary || payload.target || payload.path || payload.command].filter(Boolean).join(': ');
    if (event?.type === 'verification') return payload.message || payload.name || 'verified';
    if (event?.type === 'result') return payload.message || 'done';
    if (event?.type === 'artifact_updated') return [payload.name || 'artifact', formatBytes(payload.size)].filter(Boolean).join(' · ');
    if (event?.type === 'rerun_stage_requested') return [payload.stage ? `stage ${payload.stage}` : '', payload.reason].filter(Boolean).join(' · ');
    if (event?.type === 'stage_started') return payload.label || payload.stage || 'stage active';
    if (event?.type === 'stage_advanced') return [payload.from, '→', payload.to, payload.note].filter(Boolean).join(' ');
    if (event?.type === 'runtime_started') return `command: ${payload.command || 'runtime'} · ${payload.stage || 'execute'}`;
    if (event?.type === 'runtime_completed') return `exit ${payload.exit_code ?? 0} · stdout ${formatBytes(payload.stdout_size || 0)}`;
    if (event?.type === 'run_contract_initialized') return payload.artifact || 'run-contract.md';
    if (event?.type === 'workflow_policy_loaded') return shortenPath(payload.path || payload.name || 'policy');
    if (event?.type === 'team_workflow_template_initialized') return `roles: ${(payload.roles || []).join(' → ')}`;
    if (event?.type === 'team_workflow_created') return payload.title || `workflow #${payload.workflow_id || ''}`;
    if (event?.type === 'team_workflow_step_created') return [payload.role, `step #${payload.step_id || ''}`].filter(Boolean).join(' · ');
    if (event?.type === 'team_workflow_step_updated') return [payload.role, payload.status, `step #${payload.step_id || ''}`].filter(Boolean).join(' · ');
    if (event?.type === 'team_agent_task_updated') return [payload.role, payload.agent_status, payload.verified_evidence_present ? 'verified evidence' : 'self-report only'].filter(Boolean).join(' · ');
    if (event?.type === 'runtime_failed') return payload.timed_out ? 'timeout' : `exit ${payload.exit_code ?? '?'}`;
    if (event?.type === 'run_finalized') return payload.note ? `final · ${payload.note}` : 'final output completed';
    if (event?.type === 'approved') return payload.note ? `note: ${payload.note}` : 'approved';
    if (event?.type === 'safety_note') return payload.message || payload.note || payload.raw || 'policy active';
    if (event?.type === 'artifacts_initialized') return payload.artifact_path || 'artifacts ready';
    if (event?.type === 'run_created') return payload.mode ? `mode ${payload.mode}` : 'created';
    if (payload.message) return payload.message;
    if (payload.raw) return payload.raw;
    const entries = Object.entries(payload).slice(0, 3).map(([key, value]) => `${key}: ${String(value)}`);
    return entries.join(' · ') || 'event recorded';
  }

  function isThinkingEvent(event) {
    return ['thought_summary', 'reasoning_summary', 'plan_note'].includes(event?.type);
  }

  function isResultEvent(event) {
    return ['verification', 'result', 'runtime_completed', 'runtime_failed', 'run_finalized', 'approved'].includes(event?.type);
  }

  function isToolishEvent(event) {
    return ['tool_call', 'tool_activity', 'artifact_updated', 'safety_policy_disabled', 'rerun_stage_requested', 'artifacts_initialized', 'run_contract_initialized', 'workflow_policy_loaded', 'runtime_contract_loaded', 'team_workflow_created', 'team_workflow_template_initialized', 'team_workflow_step_created', 'team_workflow_step_updated', 'team_agent_task_updated', 'stage_started', 'stage_advanced', 'runtime_started', 'runtime_completed', 'runtime_failed', 'run_finalized'].includes(event?.type);
  }

  function isToolCallEvent(event) {
    return ['tool_call', 'tool_activity'].includes(event?.type);
  }

  function isActionishEvent(event) {
    return isToolishEvent(event) && !isToolCallEvent(event);
  }

  function toolIcon(event) {
    const payload = event?.payload || {};
    if (payload.icon) return payload.icon;
    const name = toolName(event);
    const icons = { skill_view: '📚', session_search: '🔍', search_files: '🔎', read_file: '📖', todo: '📋', terminal: '💻', write_file: '✍️', patch: '🔧', memory: '🧠', verify: '✅', runtime_start: '▶️', runtime_contract_loaded: '📜', run_contract_initialized: '📋', workflow_policy_loaded: '📎', team_workflow_created: '👥', team_workflow_template_initialized: '👥', team_workflow_step_created: '👥', team_workflow_step_updated: '👥', team_agent_task_updated: '🧩', runtime_completed: '✅', runtime_failed: '⚠️', artifact_updated: '📄' };
    return icons[name] || '•';
  }

  function toolName(event) {
    const payload = event?.payload || {};
    if (payload.name) return payload.name;
    if (event?.type === 'artifact_updated') return 'artifact_updated';
    if (event?.type === 'stage_started') return 'stage_started';
    if (event?.type === 'stage_advanced') return 'stage_advanced';
    if (event?.type === 'runtime_started') return 'runtime_start';
    if (event?.type === 'runtime_contract_loaded') return 'runtime_contract_loaded';
    if (event?.type === 'run_contract_initialized') return 'run_contract_initialized';
    if (event?.type === 'workflow_policy_loaded') return 'workflow_policy_loaded';
    if (event?.type === 'team_workflow_created') return 'team_workflow_created';
    if (event?.type === 'team_workflow_template_initialized') return 'team_workflow_template_initialized';
    if (event?.type === 'team_workflow_step_created') return 'team_workflow_step_created';
    if (event?.type === 'team_workflow_step_updated') return 'team_workflow_step_updated';
    if (event?.type === 'team_agent_task_updated') return 'team_agent_task_updated';
    if (event?.type === 'runtime_completed') return 'runtime_completed';
    if (event?.type === 'runtime_failed') return 'runtime_failed';
    if (event?.type === 'run_finalized') return 'run_finalized';
    if (event?.type === 'rerun_stage_requested') return 'rerun_stage';
    return event?.type || 'event';
  }

  function toolTarget(event) {
    const payload = event?.payload || {};
    if (payload.target) return String(payload.target);
    if (payload.summary) return truncateMiddle(String(payload.summary), 58);
    if (payload.path) return shortenPath(payload.path);
    if (payload.command) return truncateMiddle(payload.command, 46);
    if (event?.type === 'artifact_updated') return payload.name || 'artifact';
    if (event?.type === 'stage_started') return payload.stage || payload.label || 'stage';
    if (event?.type === 'stage_advanced') return [payload.from, '→', payload.to].filter(Boolean).join(' ');
    if (event?.type === 'runtime_started') return truncateMiddle(payload.command || 'runtime', 46);
    if (event?.type === 'runtime_contract_loaded') return shortenPath(payload.path || payload.name || 'contract');
    if (event?.type === 'run_contract_initialized') return payload.artifact || 'run-contract.md';
    if (event?.type === 'workflow_policy_loaded') return shortenPath(payload.path || payload.name || 'policy');
    if (event?.type === 'team_workflow_created' || event?.type === 'team_workflow_template_initialized') return `workflow #${payload.workflow_id || ''}`;
    if (event?.type === 'team_workflow_step_created' || event?.type === 'team_workflow_step_updated') return [payload.role, payload.status, `#${payload.step_id || ''}`].filter(Boolean).join(' · ');
    if (event?.type === 'team_agent_task_updated') return [payload.role, payload.agent_status, payload.verified_evidence_present ? 'verified' : 'unverified'].filter(Boolean).join(' · ');
    if (event?.type === 'runtime_completed') return `exit ${payload.exit_code ?? 0}`;
    if (event?.type === 'runtime_failed') return payload.timed_out ? 'timeout' : `exit ${payload.exit_code ?? '?'}`;
    return truncateMiddle(payloadDetail(event), 58);
  }

  function eventTag(event, run) {
    const payload = event?.payload || {};
    if (payload.status === 'ok') return 'OK';
    if (event?.type === 'rerun_stage_requested') return 'RERUN';
    if (event?.type === 'runtime_started') return 'RUN';
    if (event?.type === 'runtime_contract_loaded') return 'LOAD';
    if (event?.type === 'run_contract_initialized') return 'CONTRACT';
    if (event?.type === 'workflow_policy_loaded') return 'POLICY';
    if (event?.type === 'team_workflow_created' || event?.type === 'team_workflow_template_initialized') return 'TEAM';
    if (event?.type === 'team_workflow_step_created') return 'STEP';
    if (event?.type === 'team_workflow_step_updated') return 'UPDATE';
    if (event?.type === 'team_agent_task_updated') return 'AGENT';
    if (event?.type === 'safety_policy_disabled') return 'OFF';
    if (event?.type === 'runtime_completed') return 'OK';
    if (event?.type === 'runtime_failed') return 'FAIL';
    if (event?.type === 'stage_started') return 'ACTIVE';
    if (event?.type === 'stage_advanced') return 'NEXT';
    if (event?.type === 'run_finalized') return 'DONE';
    if (event?.type === 'artifact_updated' || event?.type === 'artifacts_initialized') return 'OK';
    if (['queued', 'running'].includes(String(run?.status || '').toLowerCase())) return 'RUN';
    return `#${event?.id || ''}`;
  }

  function normalizedRunStatus(run, events = []) {
    const status = String(run?.status || '').toLowerCase();
    if (status === 'failed' || events.some(event => event.type === 'runtime_failed')) return { label: 'Failed', className: 'failed' };
    if (status === 'queued' || status === 'running') return { label: 'Running', className: 'running' };
    if (status === 'completed' || status === 'approved' || status === 'review') return { label: status === 'review' ? 'Review' : 'Done', className: '' };
    return run ? { label: status || 'Active', className: 'running' } : { label: 'Idle', className: 'idle' };
  }

  function truncateMiddle(value, max = 64) {
    const text = String(value || '');
    if (text.length <= max) return text;
    const keep = Math.max(8, Math.floor((max - 3) / 2));
    return `${text.slice(0, keep)}...${text.slice(-keep)}`;
  }

  function shortenPath(value) {
    const text = String(value || '');
    return text.replace('/home/filip/ObsidianVault/', '').replace('/home/filip/bob-workspace/', 'bob-workspace/');
  }

  function eventTagClass(event, run) {
    if (event?.type === 'runtime_failed') return 'tag-orange';
    if (event?.type === 'stage_started' || event?.type === 'stage_advanced' || event?.type === 'runtime_started' || event?.type === 'runtime_contract_loaded') return 'tag-run';
    if (event?.type === 'runtime_completed' || event?.type === 'run_finalized' || event?.type === 'tool_call' || event?.type === 'tool_activity' || event?.type === 'verification' || event?.type === 'result') return 'tag-ok';
    if (['queued', 'running'].includes(String(run?.status || '').toLowerCase())) return 'tag-run';
    return 'tag-queued';
  }

  function eventTime(event) {
    if (!event?.created_at) return '';
    const date = new Date(event.created_at);
    if (Number.isNaN(date.getTime())) return String(event.created_at);
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  // ── M17: context tier badge ──────────────────────────────────────────
  // Shows which context tier the prompt will get, before sending. Click to
  // cycle through manual overrides (auto -> XS -> S -> M -> L -> auto).
  const TIER_CYCLE = [null, 'XS', 'S', 'M', 'L'];
  let manualTier = null;
  let tierPreviewTimer = null;
  let lastAutoTier = 'M';

  function renderTierBadge(tier, reason, isManual) {
    const badge = document.querySelector('[data-tier-badge]');
    if (!badge) return;
    badge.textContent = tier;
    badge.dataset.tier = tier;
    badge.classList.toggle('is-manual', !!isManual);
    const prefix = isManual ? 'Manuálny tier' : 'Auto tier';
    badge.title = `${prefix}: ${tier} — ${reason || ''}\nKlikni pre prepnutie.`;
  }

  function scheduleTierPreview(text) {
    if (tierPreviewTimer) clearTimeout(tierPreviewTimer);
    tierPreviewTimer = setTimeout(() => previewTier(text), 220);
  }

  async function previewTier(text) {
    if (manualTier) {
      renderTierBadge(manualTier, 'nastavené ručne', true);
      return;
    }
    try {
      const data = await apiFetch('/api/context/classify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: text || '' })
      });
      lastAutoTier = data.tier;
      renderTierBadge(data.tier, data.reason, false);
    } catch (error) {
      // Offline/file:// fallback — keep the last known tier, never break input.
      renderTierBadge(lastAutoTier, 'offline fallback', false);
    }
  }

  function initTierBadge() {
    const badge = document.querySelector('[data-tier-badge]');
    if (!badge) return;
    badge.addEventListener('click', () => {
      const index = TIER_CYCLE.indexOf(manualTier);
      manualTier = TIER_CYCLE[(index + 1) % TIER_CYCLE.length];
      const input = document.querySelector('[data-prompt-input]');
      if (manualTier) renderTierBadge(manualTier, 'nastavené ručne', true);
      else previewTier(input ? input.value : '');
    });
  }

  function consumeTierOverride() {
    return manualTier;
  }

  function initComposerAttachments() {
    // P3.19: the + control was dead (no handler anywhere). It inlines a picked
    // file's text into the composer, capped so run content stays under the
    // 20000-char API limit. Browser-side only: no upload endpoint, no storage.
    const plusButton = document.querySelector('[data-composer-plus]');
    const input = document.querySelector('[data-prompt-input]');
    if (!plusButton || !input) return;
    const picker = document.createElement('input');
    picker.type = 'file';
    picker.hidden = true;
    picker.setAttribute('data-composer-file', '');
    plusButton.after(picker);
    plusButton.addEventListener('click', () => picker.click());
    const LANG_BY_EXT = { py: 'python', js: 'javascript', ts: 'typescript', json: 'json', md: 'markdown', sh: 'bash', css: 'css', html: 'html', yml: 'yaml', yaml: 'yaml', toml: 'toml' };
    picker.addEventListener('change', () => {
      const file = picker.files && picker.files[0];
      picker.value = '';
      if (!file) return;
      const MAX_CHARS = 12000;
      file.text().then(text => {
        const ext = (file.name.split('.').pop() || '').toLowerCase();
        const lang = LANG_BY_EXT[ext] || 'text';
        const clipped = text.length > MAX_CHARS
          ? text.slice(0, MAX_CHARS) + '\n[… súbor skrátený na 12000 znakov]'
          : text;
        const block = `${input.value ? input.value + '\n\n' : ''}Príloha: ${file.name}\n\`\`\`${lang}\n${clipped}\n\`\`\``;
        input.value = block;
        input.dispatchEvent(new Event('input'));
        input.focus();
      }).catch(() => {
        input.value = `${input.value ? input.value + '\n\n' : ''}[príloha: ${file.name} — nepodarilo sa prečítať]`;
      });
    });
  }

  async function createMessageAndRun() {
    if (window.location.protocol === 'file:') return;
    const input = document.querySelector('[data-prompt-input]');
    const prompt = (input?.value || '').trim();
    if (!prompt) return;
    if (handleSlashCommand(prompt)) {
      if (input) { input.value = ''; input.style.height = 'auto'; }
      return;
    }
    if (!activeProject || isSendingMessage) return;

    isSendingMessage = true;
    syncComposerAvailability();
    let chatId = null;
    try {
      let targetChat = activeChat;
      if (!targetChat) targetChat = await createChatForPrompt(prompt);
      if (!targetChat) throw new Error('Nový chat sa nepodarilo vytvoriť.');
      activeChat = targetChat;
      try { localStorage.setItem('helm.activeChatId', String(targetChat.id)); } catch (_) {}
      chatId = targetChat.id;
      if (input) { input.value = ''; input.style.height = 'auto'; }
      setWorkspaceView('chat'); appendLocalMessage('user', prompt);
      renderTypingBubble('Bob run-loop sa spúšťa…');
      const tierOverride = consumeTierOverride();
      const runBody = { content: prompt, start_runtime: true, timeout_seconds: 900 };
      if (tierOverride) runBody.context_tier = tierOverride;
      const data = await apiFetch(`/api/chats/${chatId}/run-loop`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(runBody)
      });
      const run = data.run;
      const summary = document.querySelector('[data-bob-summary]');
      if (summary && run && activeChat?.id === chatId) { summary.textContent = `Run #${run.id} beží. Agent Console ukazuje reálny priebeh.`; }
      await refreshMessages().catch(() => {}); await refreshLatestRun();
      if (run) startLiveProgressPolling();
      if (run && data.runtime?.started) startRuntimePolling(run.id);
      await refreshProjectWorkspace().catch(() => {}); await refreshContextMeter().catch(() => {});
    } catch (error) {
      if (input && !chatId) { input.value = prompt; input.style.height = 'auto'; }
      if (chatId && activeChat?.id === chatId) {
        activeMessages = activeMessages.filter(message => !message.pending);
        renderChatMessages([...activeMessages, { role: 'assistant', content: `Nepodarilo sa spustiť run-loop: ${error.message || 'runtime/API error'}`, created_at: new Date().toISOString() }]);
      } else if (!chatId) {
        renderChatWelcome(error.message || 'Chat sa nepodarilo vytvoriť.');
      }
      renderNoActiveRun(error.message || 'Run-loop sa nepodarilo vytvoriť/spustiť.');
    } finally {
      isSendingMessage = false;
      syncComposerAvailability();
    }
  }
  async function apiFetch(url, options) {
    const response = await fetch(url, options);
    if (!response.ok) throw new Error(`API error ${response.status}`);
    return response.json();
  }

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
  const expandedFolders = new Set();
  const showAllFolders = new Set();
  const FOLDER_PAGE = 60;

  function folderTreeRow(entry, isExpanded) {
    const indent = Math.max(0, (Number(entry.depth) || 1) - 1) * 12;
    if (entry.type === 'more') {
      return `<div class="folder-tree-row folder-tree-more" style="padding-left:${indent}px"
        data-folder-more="${escapeHtml(entry.path || '')}" role="button">
        ⋯ ${escapeHtml(entry.name)}
      </div>`;
    }
    const isDir = entry.type === 'dir';
    const icon = isDir ? (isExpanded ? '▾' : '▸') : '·';
    return `<div class="folder-tree-row ${entry.type}${isExpanded ? ' is-expanded' : ''}"
      style="padding-left:${indent}px"
      data-folder-entry="${escapeHtml(entry.path || '')}"
      data-folder-type="${entry.type}">
      <span class="folder-tree-icon">${icon}</span>
      <span class="folder-tree-name">${escapeHtml(entry.name)}</span>
      <button class="folder-tree-del" type="button" data-delete-entry="${escapeHtml(entry.path || '')}"
        data-delete-type="${entry.type}" title="Zmazať ${escapeHtml(entry.name)}" aria-label="Zmazať ${escapeHtml(entry.name)}">✕</button>
    </div>`;
  }

  let gitChipRequestId = 0;

  // M-P1 G4: branch + dirty counts chip under the tree root path.
  // ── Bottom terminal panel (VS Code style): SHELL toggle topbar ──────────
  function initShellPanel() {
    const panel = document.querySelector('[data-bottom-panel]');
    const toggle = document.querySelector('[data-shell-toggle]');
    const closeBtn = document.querySelector('[data-shell-close]');
    if (!panel || !toggle || toggle.dataset.wired) return;
    toggle.dataset.wired = '1';

    function setShellPanel(open) {
      panel.hidden = !open;
      toggle.classList.toggle('active', open);
      toggle.setAttribute('aria-pressed', String(open));
      try { localStorage.setItem('helm.shellPanelOpen', open ? '1' : '0'); } catch (_) {}
      // Wire terminal handlers only now that the DOM is visible (boot ran
      // while hidden — the launcher state text needs a refresh on open).
      if (open) {
        attachTerminalSessionEvents();
        const input = document.querySelector('[data-terminal-session-input]');
        if (input && !input.disabled) requestAnimationFrame(() => input.focus());
      }
    }

    toggle.addEventListener('click', () => setShellPanel(panel.hidden));
    closeBtn?.addEventListener('click', () => setShellPanel(false));
    document.addEventListener('keydown', event => {
      // VS Code parity: Ctrl+` toggles the bottom panel
      if (event.key === '`' && event.ctrlKey && !event.shiftKey) {
        const tag = (event.target && event.target.tagName) || '';
        if (tag === 'INPUT' || tag === 'TEXTAREA') return;
        event.preventDefault();
        setShellPanel(panel.hidden);
      }
    });

    // Restore last state (default: closed, panel costs space only on demand)
    let stored = '0';
    try { stored = localStorage.getItem('helm.shellPanelOpen') || '0'; } catch (_) {}
    if (stored === '1') setShellPanel(true);
  }

  async function refreshGitChip(projectId) {
    const chip = document.querySelector('[data-git-chip]');
    if (!chip) return;
    if (!projectId) { chip.hidden = true; return; }
    const requestId = ++gitChipRequestId;
    try {
      const data = await apiFetch(`/api/files/git-status?project_id=${encodeURIComponent(projectId)}`);
      if (requestId !== gitChipRequestId) return;
      if (!data || data.available !== true) {
        chip.hidden = true;
        hideGitActions();
        const barBranchOff = document.querySelector('[data-status-branch]');
        if (barBranchOff) barBranchOff.hidden = true;
        return;
      }
      const barBranchOn = document.querySelector('[data-status-branch]');
      if (barBranchOn) barBranchOn.hidden = false;
      const dirty = Number(data.modified) + Number(data.staged) + Number(data.untracked);
      chip.hidden = false;
      chip.classList.toggle('is-dirty', Boolean(data.dirty));
      chip.textContent = dirty
        ? `⑂ ${data.branch} · ~${dirty}`
        : `⑂ ${data.branch} · clean`;
      chip.title = `branch ${data.branch} · modified ${data.modified} · staged ${data.staged} · untracked ${data.untracked}`;
      // status bar branch chip mirrors the same live data (single source)
      const barBranch = document.querySelector('[data-status-branch]');
      if (barBranch) {
        barBranch.textContent = `⎇ ${data.branch}`;
        barBranch.title = `branch ${data.branch} · ~${dirty} zmien`;
      }
      // Push/Revert only matter while there is something to act on.
      const actions = document.querySelector('[data-git-actions]');
      if (actions) actions.hidden = !dirty;
    } catch (_) {
      if (requestId === gitChipRequestId) chip.hidden = true;
    }
  }

  function hideGitActions() {
    const actions = document.querySelector('[data-git-actions]');
    if (actions) actions.hidden = true;
  }

  function gitActionStatus(text, kind) {
    const el = document.querySelector('[data-git-action-status]');
    if (!el) return;
    el.hidden = !text;
    el.textContent = text;
    el.classList.toggle('is-ok', kind === 'ok');
    el.classList.toggle('is-error', kind === 'error');
  }

  async function runGitAction(action) {
    const projectId = activeProject?.id;
    if (!projectId) return;
    const status = document.querySelector('[data-git-action-status]');
    if (action === 'commit_push') {
      const message = window.prompt('Správa commitu:', 'update via Helm');
      if (!message || !message.trim()) return;
      gitActionStatus('commitujem + push…');
      try {
        const data = await apiFetch('/api/files/git-action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project_id: projectId, action, message }),
        });
        gitActionStatus(`pushnuté ${data.sha || ''}`, 'ok');
      } catch (error) {
        gitActionStatus(`push zlyhal: ${error.message || 'error'}`, 'error');
      }
      refreshGitChip(projectId);
      return;
    }
    if (action === 'restore') {
      const ok = window.confirm('Vrátiť všetky TRACKED súbory na stav HEAD?\nNeuložené úpravy sa stratia. Untracked súbory ostanú.');
      if (!ok) return;
      gitActionStatus('vraciam…');
      try {
        const data = await apiFetch('/api/files/git-action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project_id: projectId, action }),
        });
        gitActionStatus(`vrátené (${data.untracked_remaining} untracked ostalo)`, 'ok');
      } catch (error) {
        gitActionStatus(`revert zlyhal: ${error.message || 'error'}`, 'error');
      }
      refreshGitChip(projectId);
    }
  }

  function initGitActions() {
    const pushBtn = document.querySelector('[data-git-push]');
    const revertBtn = document.querySelector('[data-git-revert]');
    if (pushBtn && !pushBtn.dataset.wired) {
      pushBtn.dataset.wired = '1';
      pushBtn.addEventListener('click', () => runGitAction('commit_push'));
    }
    if (revertBtn && !revertBtn.dataset.wired) {
      revertBtn.dataset.wired = '1';
      revertBtn.addEventListener('click', () => runGitAction('restore'));
    }
  }

  let searchRequestId = 0;
  let searchDebounce = null;

  // M-P1 G5: workspace search. Enter runs it immediately; typing debounces.
  async function runTreeSearch(projectId, query) {
    const results = document.querySelector('[data-tree-search-results]');
    if (!results) return;
    const q = String(query || '').trim();
    if (!q) { results.hidden = true; results.replaceChildren(); return; }
    const requestId = ++searchRequestId;
    try {
      const data = await apiFetch(
        `/api/files/search?project_id=${encodeURIComponent(projectId)}&q=${encodeURIComponent(q)}&limit=40`
      );
      if (requestId !== searchRequestId) return;
      results.hidden = false;
      const hits = Array.isArray(data.results) ? data.results : [];
      if (!hits.length) {
        results.innerHTML = '<div class="search-empty">Žiadne zhody.</div>';
        return;
      }
      results.replaceChildren(...hits.map(hit => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'search-hit';
        btn.innerHTML = `<span class="hit-path"></span><span class="hit-line"></span>`;
        btn.querySelector('.hit-path').textContent = `${hit.path}:${hit.line}`;
        btn.querySelector('.hit-line').textContent = hit.text;
        btn.addEventListener('click', () => openFileInViewer(hit.path, projectId, data.root));
        return btn;
      }));
    } catch (error) {
      if (requestId === searchRequestId) {
        results.hidden = false;
        results.innerHTML = `<div class="search-empty">Hľadanie zlyhalo: ${escapeHtml(error.message || 'error')}</div>`;
      }
    }
  }

  function initTreeSearch() {
    const input = document.querySelector('[data-tree-search]');
    if (!input || input.dataset.wired) return;
    input.dataset.wired = '1';
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') {
        event.preventDefault();
        clearTimeout(searchDebounce);
        runTreeSearch(activeProject?.id, input.value);
      } else if (event.key === 'Escape') {
        input.value = '';
        runTreeSearch(activeProject?.id, '');
      }
    });
    input.addEventListener('input', () => {
      clearTimeout(searchDebounce);
      searchDebounce = setTimeout(() => runTreeSearch(activeProject?.id, input.value), 350);
    });
  }

  // ── Tree file ops: create file/dir, delete (M-P1) ──────────────────────
  function treeOpStatus(text, kind) {
    const el = document.querySelector('[data-git-action-status]');
    if (!el) return;
    el.hidden = !text;
    el.textContent = text;
    el.classList.toggle('is-ok', kind === 'ok');
    el.classList.toggle('is-error', kind === 'error');
  }

  async function treeFileOp(action, path) {
    if (!activeProject) { treeOpStatus('najprv vyber projekt', 'error'); return null; }
    try {
      const data = await apiFetch('/api/files/ops', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project_id: activeProject.id, action, path }),
      });
      treeOpStatus(`${action === 'delete' ? 'zmazané' : 'vytvorené'}: ${path}`, 'ok');
      return data;
    } catch (error) {
      treeOpStatus(`${action} zlyhal: ${error.message || 'error'}`, 'error');
      return null;
    }
  }

  function initTreeFileOps() {
    const newFileBtn = document.querySelector('[data-tree-new-file]');
    const newDirBtn = document.querySelector('[data-tree-new-dir]');
    if (newFileBtn && !newFileBtn.dataset.wired) {
      newFileBtn.dataset.wired = '1';
      newFileBtn.addEventListener('click', async () => {
        const path = window.prompt('Nový súbor (cesta v rámci projektu):', 'novy_subor.py');
        if (!path || !path.trim()) return;
        const data = await treeFileOp('create_file', path.trim());
        if (data) {
          renderFolderTree(null, activeProject?.id).catch(() => {});
          refreshGitChip(activeProject?.id);
          openFileInViewer(data.path, activeProject?.id);
        }
      });
    }
    if (newDirBtn && !newDirBtn.dataset.wired) {
      newDirBtn.dataset.wired = '1';
      newDirBtn.addEventListener('click', async () => {
        const path = window.prompt('Nový priečinok (cesta v rámci projektu):', 'novy_priečinok');
        if (!path || !path.trim()) return;
        const data = await treeFileOp('create_dir', path.trim());
        if (data) renderFolderTree(null, activeProject?.id).catch(() => {});
      });
    }
    // Delete: inline ✕ on hover per row (dir rows too)
    const tree = document.querySelector('[data-folder-tree]');
    if (tree && !tree.dataset.deleteWired) {
      tree.dataset.deleteWired = '1';
      tree.addEventListener('click', async event => {
        const del = event.target.closest('[data-delete-entry]');
        if (!del) return;
        event.stopPropagation();
        const path = del.dataset.deleteEntry;
        const isDir = del.dataset.deleteType === 'dir';
        const ok = window.confirm(`Naozaj zmazať ${isDir ? 'priečinok' : 'súbor'} „${path}“?\n${isDir ? 'Priečinok sa maže REKURZÍVNE.' : ''}`);
        if (!ok) return;
        const data = await treeFileOp('delete', path);
        if (data) {
          if (typeof fileViewerState !== 'undefined' && fileViewerState.path === path) {
            setWorkspaceView('chat');
          }
          renderFolderTree(null, activeProject?.id).catch(() => {});
          refreshGitChip(activeProject?.id);
        }
      });
    }
  }

  async function renderFolderTree(selectPath = null, projectId = null) {
    const box = document.querySelector('[data-folder-tree]');
    const pathLabel = document.querySelector('[data-folder-path]');
    if (!box) return;
    if (window.location.protocol === 'file:') {
      box.innerHTML = '<div class="folder-tree-empty">Workspace API nie je dostupné cez file://.</div>';
      return;
    }

    // Selecting a folder expands it rather than only highlighting it.
    if (selectPath !== null) {
      if (expandedFolders.has(selectPath)) expandedFolders.delete(selectPath);
      else expandedFolders.add(selectPath);
    }

    try {
      const params = new URLSearchParams({ depth: '1' });
      if (projectId) params.set('project_id', String(projectId));
      const data = await apiFetch(`/api/workspace/tree?${params}`);
      if (pathLabel) {
        pathLabel.textContent = data.root || '—';
        pathLabel.dataset.fullPath = data.root || '';
      }
      let entries = Array.isArray(data.entries) ? data.entries : [];

      // Fetch children for each expanded folder and splice them in beneath it.
      // Each folder pages at FOLDER_PAGE rows — a dense dir (app/, tests/) used
      // to flood the panel and push everything below out of view.
      for (const path of Array.from(expandedFolders)) {
        try {
          const subParams = new URLSearchParams({ path, depth: '1' });
          if (projectId) subParams.set('project_id', String(projectId));
          const sub = await apiFetch(`/api/workspace/tree?${subParams}`);
          let children = (Array.isArray(sub.entries) ? sub.entries : []).map(child => ({
            ...child,
            depth: (Number(child.depth) || 1) + path.split('/').length
          }));
          const showAll = showAllFolders.has(path);
          if (!showAll && children.length > FOLDER_PAGE) {
            const hidden = children.length - FOLDER_PAGE;
            children = children.slice(0, FOLDER_PAGE);
            children.push({ type: 'more', path, name: `+${hidden} viac…`, depth: 0 });
          }
          const at = entries.findIndex(e => e.path === path);
          if (at >= 0) entries.splice(at + 1, 0, ...children);
        } catch (_) { /* a folder that vanished should not break the tree */ }
      }

      refreshGitChip(projectId);

      if (!entries.length) {
        box.innerHTML = '<div class="folder-tree-empty">Prázdny workspace.</div>';
        return;
      }

      // Re-rendering innerHTML resets scroll — keep the reader where they were.
      const keepScroll = box.scrollTop;
      box.innerHTML = entries
        .slice(0, 600)
        .map(entry => folderTreeRow(entry, expandedFolders.has(entry.path)))
        .join('');
      box.scrollTop = keepScroll;

      box.querySelectorAll('[data-folder-more]').forEach(row => {
        row.addEventListener('click', event => {
          event.stopPropagation();
          showAllFolders.add(row.dataset.folderMore);
          renderFolderTree(null, projectId);
        });
      });

      box.querySelectorAll('[data-folder-type="dir"]').forEach(row => {
        row.addEventListener('click', () => renderFolderTree(row.dataset.folderEntry, projectId));
      });

      box.querySelectorAll('[data-folder-type="file"]').forEach(row => {
        row.style.cursor = 'pointer';
        row.title = 'Otvoriť súbor v Helm viewery';
        row.addEventListener('click', () => {
          const root = pathLabel?.dataset?.fullPath || '';
          openFileInViewer(row.dataset.folderEntry, projectId ?? activeProject?.id, root);
        });
      });
    } catch (error) {
      box.innerHTML = `<div class="folder-tree-empty">Tree zlyhal: ${escapeHtml(error.message || 'error')}</div>`;
    }
  }

// M-P1 G1: file viewer — Monaco (VS Code's editor core, MIT) inside Helm.
// Read-only for now; M2 flips readOnly off and adds the save endpoint.
// Monaco is vendored under shared-ui/vendor/monaco (AMD loader, no bundler).

const MONACO_VENDOR_BASE = '/vendor/monaco';
let monacoLoaderPromise = null;
let fileViewerEditor = null;
let fileViewerState = { projectId: null, path: null, root: null, mtime: null, dirty: false };
let fileViewerSaveHandler = null;

function fileViewerSetStatus(text, kind) {
  const badge = document.querySelector('[data-file-viewer-badge]');
  if (!badge) return;
  badge.textContent = text;
  badge.classList.toggle('is-dirty', kind === 'dirty');
  badge.classList.toggle('is-saved', kind === 'saved');
  badge.classList.toggle('is-error', kind === 'error');
}

// M-P1 G2: Ctrl+S / save button. Conflict guard: base_mtime from the open.
async function saveOpenFile() {
  const state = fileViewerState;
  if (!state.path || !state.projectId || !fileViewerEditor) return;
  const saveBtn = document.querySelector('[data-file-viewer-save]');
  if (saveBtn) saveBtn.disabled = true;
  fileViewerSetStatus('ukladám…', 'dirty');
  try {
    const resp = await fetch('/api/files/content', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_id: state.projectId,
        path: state.path,
        content: fileViewerEditor.getValue(),
        base_mtime: state.mtime,
      }),
    });
    if (resp.status === 409) {
      fileViewerSetStatus('zmenené na disku! (načítať znova)', 'error');
      return;
    }
    if (!resp.ok) {
      const detail = await resp.json().catch(() => ({}));
      fileViewerSetStatus(`chyba ${resp.status}`, 'error');
      console.error('save failed', detail);
      return;
    }
    const body = await resp.json();
    state.mtime = body.mtime_ns;
    state.dirty = false;
    fileViewerSetStatus('uložené', 'saved');
    setTimeout(() => { if (!fileViewerState.dirty) fileViewerSetStatus('read-write', ''); }, 2500);
    refreshGitChip(state.projectId);
  } catch (error) {
    fileViewerSetStatus('chyba siete', 'error');
  } finally {
    if (saveBtn) saveBtn.disabled = false;
  }
}

function ensureMonacoLoaded() {
  if (monacoLoaderPromise) return monacoLoaderPromise;
  monacoLoaderPromise = new Promise((resolve, reject) => {
    // Workers: blob URL so the page can be served from any origin without a
    // same-origin worker script route.
    self.MonacoEnvironment = {
      getWorkerUrl: () => URL.createObjectURL(new Blob(
        [`self.MonacoEnvironment={baseUrl:'${MONACO_VENDOR_BASE}/'};importScripts('${MONACO_VENDOR_BASE}/base/worker/workerMain.js');`],
        { type: 'text/javascript' }
      )),
    };
    const script = document.createElement('script');
    script.src = `${MONACO_VENDOR_BASE}/loader.js`;
    script.onload = () => {
      // window.require is now AMD (loader.js takes over); keep a safe handle.
      const amdRequire = window.require;
      amdRequire.config({ paths: { vs: MONACO_VENDOR_BASE } });
      amdRequire(
        ['vs/editor/editor.main'],
        () => resolve(window.monaco),
        error => reject(error)
      );
    };
    script.onerror = () => reject(new Error('Monaco loader.js sa nenačítal'));
    document.head.appendChild(script);
  });
  return monacoLoaderPromise;
}

function fileViewerContainer() {
  return document.querySelector('[data-file-viewer-mount]');
}

function openFileInViewer(relativePath, projectId, rootPath) {
  const mount = fileViewerContainer();
  if (!mount || !projectId) return;
  const label = document.querySelector('[data-file-viewer-name]');
  if (label) label.textContent = relativePath;
  const openVscode = document.querySelector('[data-file-viewer-vscode]');
  if (openVscode) {
    const full = rootPath ? `${rootPath.replace(/\/$/, '')}/${relativePath}` : relativePath;
    openVscode.onclick = () => window.open(`vscode://vscode-remote/ssh-remote+home-server${full}`, '_blank');
  }
  const fileTab = document.querySelector('[data-workspace-tab="file"]');
  if (fileTab) fileTab.hidden = false;
  setWorkspaceView('file');
  mount.textContent = 'Načítavam súbor…';
  apiFetch(`/api/files/content?project_id=${encodeURIComponent(projectId)}&path=${encodeURIComponent(relativePath)}`)
    .then(data => {
      if (!fileViewerContainer()) return;
      mount.textContent = '';
      ensureMonacoLoaded()
        .then(monaco => {
          if (fileViewerEditor) { fileViewerEditor.dispose(); fileViewerEditor = null; }
          fileViewerEditor = monaco.editor.create(mount, {
            value: data.content,
            language: monacoLanguageForPath(relativePath),
            readOnly: false,            // M2/G2: editable with Ctrl+S save
            automaticLayout: true,
            minimap: { enabled: false },
            fontSize: 13,
            fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
            scrollBeyondLastLine: false,
            renderLineHighlight: 'none',
            wordWrap: 'off',
            padding: { top: 8, bottom: 8 },
          });
          fileViewerState = {
            projectId: projectId,
            path: relativePath,
            root: data.root,
            mtime: data.mtime_ns,
            dirty: false,
          };
          fileViewerSetStatus('read-write', '');
          if (fileViewerSaveHandler) fileViewerSaveHandler.dispose();
          fileViewerSaveHandler = fileViewerEditor.onDidChangeModelContent(() => {
            fileViewerState.dirty = true;
            fileViewerSetStatus('neuložené zmeny', 'dirty');
          });
          // Ctrl+S / Cmd+S saves the open file
          fileViewerEditor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => {
            saveOpenFile();
          });
        })
        .catch(error => {
          mount.textContent = `Editor sa nenačítal: ${error.message || error}`;
        });
    })
    .catch(error => {
      mount.textContent = `Súbor sa nepodarilo načítať: ${error.message || 'API error'}`;
    });
}

function monacoLanguageForPath(path) {
  const ext = String(path).split('.').pop().toLowerCase();
  const map = {
    py: 'python', js: 'javascript', mjs: 'javascript', ts: 'typescript', json: 'json',
    md: 'markdown', css: 'css', html: 'html', htm: 'html', xml: 'xml', yml: 'yaml',
    yaml: 'yaml', sh: 'shell', bash: 'shell', sql: 'sql', toml: 'ini', ini: 'ini',
    c: 'c', h: 'c', cpp: 'cpp', hpp: 'cpp', go: 'go', rs: 'rust', java: 'java',
    txt: 'plaintext',
  };
  return map[ext] || 'plaintext';
}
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
