/*
 * NManager's game engine, running inside the browser.
 *
 * This background thread ("Web Worker") loads Pyodide -- Python compiled for
 * the web -- and the game's own Python code, then answers the app's
 * requests ("POST /api/race-weekend/run", ...) by calling the same main.py
 * functions a server would (backend/app/browser_runtime.py). It runs off
 * the page's main thread, so the screen never freezes while races sim.
 *
 * Storage: saves, settings and the league in progress live in a folder
 * (/nmdata) kept in the browser's permanent storage (IndexedDB). After
 * anything changes, the league in progress is written there a moment
 * later (and right away when the app is hidden or closed).
 *
 * Offline: every file this needs is read from the app's offline cache
 * first (see sw.js), so the engine starts with no connection.
 */
/* global loadPyodide */

const PYODIDE_DIR = 'pyodide/';
const DATA_DIR = '/nmdata';
const GAME_DIR = '/nmgame';
const PERSIST_DELAY_MS = 1200;

let py = null;
let runtime = null;
let ready = false;
const waiting = [];
let persistTimer = null;
let dirty = false;
let syncing = false;

const post = (msg) => self.postMessage(msg);
const status = (stage, detail) => post({ type: 'status', stage, detail });

// Read from the offline cache first, then the network.
const networkFetch = self.fetch.bind(self);
self.fetch = async (input, init) => {
  try {
    if (self.caches) {
      const hit = await caches.match(input, { ignoreSearch: true });
      if (hit) return hit;
    }
  } catch (err) {
    // no cache available -- use the network
  }
  return networkFetch(input, init);
};

async function loadScript(url) {
  const res = await self.fetch(url);
  if (!res.ok) throw new Error(`Couldn't load ${url} (${res.status})`);
  const blobUrl = URL.createObjectURL(new Blob([await res.text()], { type: 'text/javascript' }));
  try {
    importScripts(blobUrl);
  } finally {
    URL.revokeObjectURL(blobUrl);
  }
}

function syncStorage(populate) {
  return new Promise((resolve, reject) => {
    py.FS.syncfs(populate, (err) => (err ? reject(err) : resolve()));
  });
}

async function boot() {
  try {
    status('python', 'Loading Python...');
    await loadScript(`${PYODIDE_DIR}pyodide.js`);
    await loadScript(`${PYODIDE_DIR}pyodide.asm.js`);
    py = await loadPyodide({
      indexURL: PYODIDE_DIR,
      stdout: () => {},
      stderr: (text) => console.warn(text),
    });

    status('game', 'Loading the game...');
    const res = await self.fetch('game-files.json');
    if (!res.ok) throw new Error(`Couldn't load the game files (${res.status})`);
    const bundle = await res.json();
    for (const [path, text] of Object.entries(bundle.files)) {
      const full = `${GAME_DIR}/${path}`;
      py.FS.mkdirTree(full.slice(0, full.lastIndexOf('/')));
      py.FS.writeFile(full, text);
    }

    status('saves', 'Opening your saves...');
    py.FS.mkdirTree(DATA_DIR);
    py.FS.mount(py.FS.filesystems.IDBFS, {}, DATA_DIR);
    await syncStorage(true);

    py.runPython(`import sys\nsys.path.insert(0, ${JSON.stringify(GAME_DIR)})`);
    runtime = py.pyimport('app.browser_runtime');
    const started = runtime.start(DATA_DIR);
    const restored = started.get('restored');
    started.destroy();

    ready = true;
    status('ready', { restored, version: bundle.version });
    while (waiting.length) dispatch(waiting.shift());
  } catch (err) {
    status('error', String((err && err.stack) || err));
  }
}

function dispatch(msg) {
  if (msg.type === 'export') handleExport(msg);
  else if (msg.type === 'import') handleImport(msg);
  else handleRequest(msg);
}

function handleRequest({ id, method, path, body }) {
  let text;
  try {
    text = runtime.handle(method, path, body ?? null);
  } catch (err) {
    text = JSON.stringify({ status: 500, body: { detail: String((err && err.message) || err) } });
  }
  post({ type: 'response', id, text });
  if (method !== 'GET') markChanged();
}

// Save files move as raw bytes, straight from/to storage -- a long league's
// save is many MB, too big to pass around as text.
function handleExport({ id, slot }) {
  try {
    const path = runtime.export_save_path(slot);
    if (!path) {
      post({ type: 'response', id, text: JSON.stringify({ status: 404, body: { detail: `No save found named '${slot}'.` } }) });
      return;
    }
    const bytes = py.FS.readFile(path);
    post({ type: 'file', id, bytes }, [bytes.buffer]);
    markChanged(); // an older save may have been converted on the way out
  } catch (err) {
    post({ type: 'response', id, text: JSON.stringify({ status: 500, body: { detail: String((err && err.message) || err) } }) });
  }
}

function handleImport({ id, slot, bytes }) {
  let text;
  try {
    const path = '/tmp/nm-import.bin';
    py.FS.writeFile(path, new Uint8Array(bytes));
    text = runtime.import_save_file(slot, path);
  } catch (err) {
    text = JSON.stringify({ status: 500, body: { detail: String((err && err.message) || err) } });
  }
  post({ type: 'response', id, text });
  markChanged();
}

function markChanged() {
  dirty = true;
  clearTimeout(persistTimer);
  persistTimer = setTimeout(persistNow, PERSIST_DELAY_MS);
}

async function persistNow() {
  clearTimeout(persistTimer);
  if (!ready || !dirty) return;
  if (syncing) {
    persistTimer = setTimeout(persistNow, 300);
    return;
  }
  dirty = false;
  syncing = true;
  try {
    runtime.persist_current();
    await syncStorage(false);
    post({ type: 'persisted' });
  } catch (err) {
    console.warn('Saving the league in progress failed:', err);
    dirty = true;
  } finally {
    syncing = false;
  }
}

self.onmessage = (event) => {
  const msg = event.data || {};
  if (msg.type === 'request' || msg.type === 'export' || msg.type === 'import') {
    if (ready) dispatch(msg);
    else waiting.push(msg);
  } else if (msg.type === 'flush') {
    persistNow();
  } else if (msg.type === 'memory') {
    // How much memory the engine has claimed (it never shrinks) -- for
    // checking that big leagues stay within what phones allow.
    post({ type: 'memory', id: msg.id, bytes: py ? py._module.HEAP8.length : 0 });
  }
};

boot();
