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

