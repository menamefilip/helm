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
