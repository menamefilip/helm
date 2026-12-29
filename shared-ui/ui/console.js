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
