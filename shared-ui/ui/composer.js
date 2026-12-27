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

