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

