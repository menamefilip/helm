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

