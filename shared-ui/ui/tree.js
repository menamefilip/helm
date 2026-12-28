  const expandedFolders = new Set();

  function folderTreeRow(entry, isExpanded) {
    const indent = Math.max(0, (Number(entry.depth) || 1) - 1) * 12;
    const isDir = entry.type === 'dir';
    const icon = isDir ? (isExpanded ? '▾' : '▸') : '·';
    return `<div class="folder-tree-row ${entry.type}${isExpanded ? ' is-expanded' : ''}"
      style="padding-left:${indent}px"
      data-folder-entry="${escapeHtml(entry.path || '')}"
      data-folder-type="${entry.type}">
      <span class="folder-tree-icon">${icon}</span>
      <span class="folder-tree-name">${escapeHtml(entry.name)}</span>
    </div>`;
  }

  let gitChipRequestId = 0;

  // M-P1 G4: branch + dirty counts chip under the tree root path.
  async function refreshGitChip(projectId) {
    const chip = document.querySelector('[data-git-chip]');
    if (!chip) return;
    if (!projectId) { chip.hidden = true; return; }
    const requestId = ++gitChipRequestId;
    try {
      const data = await apiFetch(`/api/files/git-status?project_id=${encodeURIComponent(projectId)}`);
      if (requestId !== gitChipRequestId) return;
      if (!data || data.available !== true) { chip.hidden = true; return; }
      const dirty = Number(data.modified) + Number(data.staged) + Number(data.untracked);
      chip.hidden = false;
      chip.classList.toggle('is-dirty', Boolean(data.dirty));
      chip.textContent = dirty
        ? `⑂ ${data.branch} · ~${dirty}`
        : `⑂ ${data.branch} · clean`;
      chip.title = `branch ${data.branch} · modified ${data.modified} · staged ${data.staged} · untracked ${data.untracked}`;
    } catch (_) {
      if (requestId === gitChipRequestId) chip.hidden = true;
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
      for (const path of Array.from(expandedFolders)) {
        try {
          const subParams = new URLSearchParams({ path, depth: '1' });
          if (projectId) subParams.set('project_id', String(projectId));
          const sub = await apiFetch(`/api/workspace/tree?${subParams}`);
          const children = (Array.isArray(sub.entries) ? sub.entries : []).map(child => ({
            ...child,
            depth: (Number(child.depth) || 1) + path.split('/').length
          }));
          const at = entries.findIndex(e => e.path === path);
          if (at >= 0) entries.splice(at + 1, 0, ...children);
        } catch (_) { /* a folder that vanished should not break the tree */ }
      }

      refreshGitChip(projectId);

      if (!entries.length) {
        box.innerHTML = '<div class="folder-tree-empty">Prázdny workspace.</div>';
        return;
      }

      box.innerHTML = entries
        .slice(0, 300)
        .map(entry => folderTreeRow(entry, expandedFolders.has(entry.path)))
        .join('');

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

