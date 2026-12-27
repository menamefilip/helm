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

