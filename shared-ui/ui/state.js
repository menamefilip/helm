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

