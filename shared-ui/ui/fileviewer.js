// M-P1 G1: file viewer — Monaco (VS Code's editor core, MIT) inside Helm.
// Read-only for now; M2 flips readOnly off and adds the save endpoint.
// Monaco is vendored under shared-ui/vendor/monaco (AMD loader, no bundler).

const MONACO_VENDOR_BASE = '/vendor/monaco';
let monacoLoaderPromise = null;
let fileViewerEditor = null;
let fileViewerState = { projectId: null, path: null, root: null, mtime: null, dirty: false };
let fileViewerSaveHandler = null;

function fileViewerSetStatus(text, kind) {
  const badge = document.querySelector('[data-file-viewer-badge]');
  if (!badge) return;
  badge.textContent = text;
  badge.classList.toggle('is-dirty', kind === 'dirty');
  badge.classList.toggle('is-saved', kind === 'saved');
  badge.classList.toggle('is-error', kind === 'error');
}

// M-P1 G2: Ctrl+S / save button. Conflict guard: base_mtime from the open.
async function saveOpenFile() {
  const state = fileViewerState;
  if (!state.path || !state.projectId || !fileViewerEditor) return;
  const saveBtn = document.querySelector('[data-file-viewer-save]');
  if (saveBtn) saveBtn.disabled = true;
  fileViewerSetStatus('ukladám…', 'dirty');
  try {
    const resp = await fetch('/api/files/content', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_id: state.projectId,
        path: state.path,
        content: fileViewerEditor.getValue(),
        base_mtime: state.mtime,
      }),
    });
    if (resp.status === 409) {
      fileViewerSetStatus('zmenené na disku! (načítať znova)', 'error');
      return;
    }
    if (!resp.ok) {
      const detail = await resp.json().catch(() => ({}));
      fileViewerSetStatus(`chyba ${resp.status}`, 'error');
      console.error('save failed', detail);
      return;
    }
    const body = await resp.json();
    state.mtime = body.mtime_ns;
    state.dirty = false;
    fileViewerSetStatus('uložené', 'saved');
    setTimeout(() => { if (!fileViewerState.dirty) fileViewerSetStatus('read-write', ''); }, 2500);
    refreshGitChip(state.projectId);
  } catch (error) {
    fileViewerSetStatus('chyba siete', 'error');
  } finally {
    if (saveBtn) saveBtn.disabled = false;
  }
}

function ensureMonacoLoaded() {
  if (monacoLoaderPromise) return monacoLoaderPromise;
  monacoLoaderPromise = new Promise((resolve, reject) => {
    // Workers: blob URL so the page can be served from any origin without a
    // same-origin worker script route.
    self.MonacoEnvironment = {
      getWorkerUrl: () => URL.createObjectURL(new Blob(
        [`self.MonacoEnvironment={baseUrl:'${MONACO_VENDOR_BASE}/'};importScripts('${MONACO_VENDOR_BASE}/base/worker/workerMain.js');`],
        { type: 'text/javascript' }
      )),
    };
    const script = document.createElement('script');
    script.src = `${MONACO_VENDOR_BASE}/loader.js`;
    script.onload = () => {
      // window.require is now AMD (loader.js takes over); keep a safe handle.
      const amdRequire = window.require;
      amdRequire.config({ paths: { vs: MONACO_VENDOR_BASE } });
      amdRequire(
        ['vs/editor/editor.main'],
        () => resolve(window.monaco),
        error => reject(error)
      );
    };
    script.onerror = () => reject(new Error('Monaco loader.js sa nenačítal'));
    document.head.appendChild(script);
  });
  return monacoLoaderPromise;
}

function fileViewerContainer() {
  return document.querySelector('[data-file-viewer-mount]');
}

function openFileInViewer(relativePath, projectId, rootPath) {
  const mount = fileViewerContainer();
  if (!mount || !projectId) return;
  const label = document.querySelector('[data-file-viewer-name]');
  if (label) label.textContent = relativePath;
  const openVscode = document.querySelector('[data-file-viewer-vscode]');
  if (openVscode) {
    const full = rootPath ? `${rootPath.replace(/\/$/, '')}/${relativePath}` : relativePath;
    openVscode.onclick = () => window.open(`vscode://vscode-remote/ssh-remote+home-server${full}`, '_blank');
  }
  const fileTab = document.querySelector('[data-workspace-tab="file"]');
  if (fileTab) fileTab.hidden = false;
  setWorkspaceView('file');
  mount.textContent = 'Načítavam súbor…';
  apiFetch(`/api/files/content?project_id=${encodeURIComponent(projectId)}&path=${encodeURIComponent(relativePath)}`)
    .then(data => {
      if (!fileViewerContainer()) return;
      mount.textContent = '';
      ensureMonacoLoaded()
        .then(monaco => {
          if (fileViewerEditor) { fileViewerEditor.dispose(); fileViewerEditor = null; }
          fileViewerEditor = monaco.editor.create(mount, {
            value: data.content,
            language: monacoLanguageForPath(relativePath),
            readOnly: false,            // M2/G2: editable with Ctrl+S save
            automaticLayout: true,
            minimap: { enabled: false },
            fontSize: 13,
            fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
            scrollBeyondLastLine: false,
            renderLineHighlight: 'none',
            wordWrap: 'off',
            padding: { top: 8, bottom: 8 },
          });
          fileViewerState = {
            projectId: projectId,
            path: relativePath,
            root: data.root,
            mtime: data.mtime_ns,
            dirty: false,
          };
          fileViewerSetStatus('read-write', '');
          if (fileViewerSaveHandler) fileViewerSaveHandler.dispose();
          fileViewerSaveHandler = fileViewerEditor.onDidChangeModelContent(() => {
            fileViewerState.dirty = true;
            fileViewerSetStatus('neuložené zmeny', 'dirty');
          });
          // Ctrl+S / Cmd+S saves the open file
          fileViewerEditor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => {
            saveOpenFile();
          });
        })
        .catch(error => {
          mount.textContent = `Editor sa nenačítal: ${error.message || error}`;
        });
    })
    .catch(error => {
      mount.textContent = `Súbor sa nepodarilo načítať: ${error.message || 'API error'}`;
    });
}

function monacoLanguageForPath(path) {
  const ext = String(path).split('.').pop().toLowerCase();
  const map = {
    py: 'python', js: 'javascript', mjs: 'javascript', ts: 'typescript', json: 'json',
    md: 'markdown', css: 'css', html: 'html', htm: 'html', xml: 'xml', yml: 'yaml',
    yaml: 'yaml', sh: 'shell', bash: 'shell', sql: 'sql', toml: 'ini', ini: 'ini',
    c: 'c', h: 'c', cpp: 'cpp', hpp: 'cpp', go: 'go', rs: 'rust', java: 'java',
    txt: 'plaintext',
  };
  return map[ext] || 'plaintext';
}
