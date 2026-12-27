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
    const tgChip = document.querySelector('[data-status-telegram]');
    if (tgChip) {
      const enabled = data?.auto_sync?.enabled;
      const last = data?.auto_sync?.last_sync_status || 'idle';
      tgChip.textContent = data ? `TG ${enabled ? 'auto' : 'off'} · ${last} · ${inboxCount} new` : 'TG sync —';
    }
    const memChip = document.querySelector('[data-status-memory]');
    if (memChip) memChip.textContent = 'MEM persistent';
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

