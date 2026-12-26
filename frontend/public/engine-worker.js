/*
 * NManager's game engine, running inside the browser.
 *
 * This background thread ("Web Worker") loads Pyodide -- Python compiled for
 * the web -- and the game's own Python code, then answers the app's
 * requests ("POST /api/race-weekend/run", ...) by calling the same main.py
 * functions a server would (backend/app/browser_runtime.py). It runs off
 * the page's main thread, so the screen never freezes while races sim.
 *
 * Storage: settings, the save list and the league in progress live in a
 * folder (/nmdata) kept in the browser's permanent storage (IndexedDB).
 * After anything changes, the league in progress is written there a moment
 * later (and right away when the app is hidden or closed). The save files
 * themselves are kept in a separate IndexedDB store and only brought into
 * the engine's memory (/nmsaves) while one is being loaded or exported --
 * a phone can't spare memory for every save at once.
 *
 * Offline: every file this needs is read from the app's offline cache
 * first (see sw.js), so the engine starts with no connection.
 */
/* global loadPyodide */

const PYODIDE_DIR = 'pyodide/';
const DATA_DIR = '/nmdata';
const GAME_DIR = '/nmgame';
const SAVES_DIR = '/nmsaves';
const OLD_SAVES_DIR = '/nmdata/saves';
const PERSIST_DELAY_MS = 1200;

let py = null;
let runtime = null;
let ready = false;
const waiting = [];
let persistTimer = null;
let dirty = false;
let syncing = false;
let queue = Promise.resolve();
// Set if Python itself crashes (it can when a phone runs out of memory).
// From then on nothing is written to storage: what's stored stays as it was.
let broken = false;
// Save files brought in for this request: name -> the file node written.
let fetched = {};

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
    py.FS.mkdirTree(SAVES_DIR);
    await moveOldSaveFiles();

    py.runPython(`import sys\nsys.path.insert(0, ${JSON.stringify(GAME_DIR)})`);
    runtime = py.pyimport('app.browser_runtime');
    const started = runtime.start(DATA_DIR);
    const restored = started.get('restored');
    started.destroy();

    ready = true;
    status('ready', { restored, version: bundle.version });
    while (waiting.length) enqueue(waiting.shift());
  } catch (err) {
    status('error', String((err && err.stack) || err));
  }
}

// --- Save files, kept in their own IndexedDB store --------------------------
let savesDb = null;
function openSavesDb() {
  if (savesDb) return Promise.resolve(savesDb);
  return new Promise((resolve, reject) => {
    const req = indexedDB.open('nmanager-save-files', 1);
    req.onupgradeneeded = () => req.result.createObjectStore('files');
    req.onsuccess = () => { savesDb = req.result; resolve(savesDb); };
    req.onerror = () => reject(req.error);
  });
}
async function savesTx(mode, fn) {
  const db = await openSavesDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('files', mode);
    const result = fn(tx.objectStore('files'));
    tx.oncomplete = () => resolve(result && 'result' in result ? result.result : undefined);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}
// Browsers won't store one item over about 127 MB (a default league gets
// there after some 230 seasons), so a big save is stored in pieces, all or
// nothing: "name" holds { parts: n }, "name#0", "name#1"... the bytes.
const PIECE_BYTES = 32 * 1024 * 1024;
const piecesOf = (name) => IDBKeyRange.bound(`${name}#`, `${name}#\uffff`);
const putSaveFile = (name, bytes) => savesTx('readwrite', (store) => {
  store.delete(piecesOf(name));
  if (bytes.length <= PIECE_BYTES) {
    store.put(bytes, name);
    return;
  }
  let parts = 0;
  for (let at = 0; at < bytes.length; at += PIECE_BYTES) {
    store.put(bytes.slice(at, at + PIECE_BYTES), `${name}#${parts}`);
    parts += 1;
  }
  store.put({ parts, size: bytes.length }, name);
});
const deleteSaveFile = (name) => savesTx('readwrite', (store) => {
  store.delete(piecesOf(name));
  store.delete(name);
});
// Hands each piece of a stored save to write(bytes, at); false if there's
// no such save.
async function readSaveFile(name, write) {
  const get = (key) => savesTx('readonly', (store) => store.get(key));
  const found = await get(name);
  if (!found) return false;
  if (!found.parts) {
    write(found, 0);
    return true;
  }
  let at = 0;
  for (let i = 0; i < found.parts; i += 1) {
    const piece = await get(`${name}#${i}`);
    if (!piece) throw new Error(`A piece of ${name} is missing.`);
    write(piece, at);
    at += piece.length;
  }
  return true;
}

const isSaveFile = (name) => name.endsWith('.nms') || name.endsWith('.json.z');
const slotHex = (slot) => Array.from(new TextEncoder().encode(String(slot || '').trim()))
  .map((b) => b.toString(16).padStart(2, '0')).join('');

function listDir(path) {
  try {
    return py.FS.readdir(path).filter((n) => n !== '.' && n !== '..');
  } catch (err) {
    return [];
  }
}

// Saves made before this version sit in /nmdata/saves (so in memory):
// move them to the save-file store once.
async function moveOldSaveFiles() {
  let moved = false;
  for (const name of listDir(OLD_SAVES_DIR)) {
    if (!isSaveFile(name)) continue;
    const path = `${OLD_SAVES_DIR}/${name}`;
    await putSaveFile(name, py.FS.readFile(path));
    py.FS.unlink(path);
    moved = true;
  }
  if (moved) await syncStorage(false);
}

// Bring a save's file(s) into the engine before it's read. A copy that
// can't be written whole (out of memory) is removed, never left half-done.
async function fetchSaveFiles(slot) {
  const hex = slotHex(slot);
  for (const name of [`${hex}.nms`, `${hex}.json.z`]) {
    const path = `${SAVES_DIR}/${name}`;
    let file = null;
    try {
      const there = await readSaveFile(name, (bytes, at) => {
        if (!file) file = py.FS.open(path, 'w');
        py.FS.write(file, bytes, 0, bytes.length, at);
      });
      if (!there) continue;
      py.FS.close(file);
      file = null;
      fetched[name] = py.FS.stat(path).ino;
    } catch (err) {
      try { if (file) py.FS.close(file); } catch (e) { /* closed */ }
      try { py.FS.unlink(path); } catch (e) { /* not there */ }
      throw err;
    }
  }
}

const SAVE_MAGIC = 'NMSAVE';
function looksLikeSave(name, bytes) {
  if (!bytes || bytes.length < 16) return false;
  if (!name.endsWith('.nms')) return true;
  return String.fromCharCode(...bytes.subarray(0, SAVE_MAGIC.length)) === SAVE_MAGIC;
}

// After a request: any save file the engine wrote goes to the store, and
// none stay in memory. A file only brought in to be read is never written
// back -- so a load that fails partway can't damage the save.
async function storeSaveFiles() {
  const brought = fetched;
  fetched = {};
  for (const name of listDir(SAVES_DIR)) {
    const path = `${SAVES_DIR}/${name}`;
    try {
      let unchanged = false;
      try { unchanged = name in brought && py.FS.stat(path).ino === brought[name]; } catch (e) { unchanged = true; }
      if (!broken && !unchanged && isSaveFile(name)) {
        const bytes = py.FS.readFile(path);
        if (looksLikeSave(name, bytes)) await putSaveFile(name, bytes);
        else console.warn(`Not storing ${name}: it isn't a whole save file.`);
      }
    } finally {
      try { py.FS.unlink(path); } catch (e) { /* already gone */ }
    }
  }
}

const OUT_OF_MEMORY_NOTE = 'The game ran out of memory. Close and reopen the app: your saves are safe.';
// Silly Season changes the whole league at once: it's stored before the
// recap goes to the page, so a phone that gives out while showing it still
// reopens in the new season. Each step is noted for the page (client.js).
const STORE_BEFORE_REPLY = new Set(['/api/silly-season/run']);
const step = (name) => post({ type: 'step', step: name });

function crashed(err) {
  broken = true;
  clearTimeout(persistTimer);
  console.warn('The engine stopped:', err);
  status('error', `${OUT_OF_MEMORY_NOTE}\n\n(${String((err && err.message) || err).slice(0, 300)})`);
}

// One request at a time, in order (some need a save file fetched first).
function enqueue(msg) {
  queue = queue.then(() => dispatch(msg)).catch((err) => console.warn(err));
}

async function dispatch(msg) {
  try {
    if (msg.type === 'export') {
      await fetchSaveFiles(msg.slot);
      handleExport(msg);
    } else if (msg.type === 'import') {
      await replyOnceStored(msg.id, handleImport(msg), msg.slot);
    } else {
      const path = String(msg.path || '').split('?')[0];
      if (msg.method === 'POST' && path === '/api/load') {
        let slot = null;
        try { slot = JSON.parse(msg.body || '{}').slot_name; } catch (err) { slot = null; }
        if (slot) {
          try {
            await fetchSaveFiles(slot);
          } catch (err) {
            post({ type: 'response', id: msg.id, text: JSON.stringify({ status: 507, body: { detail: `Not enough memory to open '${slot}' right now. The save is unharmed: close and reopen the app, then load it before doing anything else.` } }) });
            return;
          }
        }
      }
      // Say "saved" only once the browser has really stored it.
      if (msg.method === 'POST' && path === '/api/save') {
        let slot = '';
        try { slot = JSON.parse(msg.body || '{}').slot_name || ''; } catch (err) { slot = ''; }
        await replyOnceStored(msg.id, handleRequest(msg, true), slot);
        return;
      }
      if (msg.method === 'POST' && STORE_BEFORE_REPLY.has(path)) {
        step('running');
        const text = handleRequest(msg, true);
        if (text === null) return; // (already answered)
        step('storing');
        try {
          await storeSaveFiles(); // the autosave first, so both aren't in memory at once
          while (syncing) await new Promise((done) => setTimeout(done, 50));
          await persistNow();
        } catch (err) {
          console.warn(err);
        }
        step('showing');
        post({ type: 'response', id: msg.id, text });
        return;
      }
      handleRequest(msg);
      if (msg.method === 'DELETE' && path.startsWith('/api/saves/')) {
        const hex = slotHex(decodeURIComponent(path.slice('/api/saves/'.length)));
        await deleteSaveFile(`${hex}.nms`);
        await deleteSaveFile(`${hex}.json.z`);
      }
    }
  } finally {
    await storeSaveFiles();
  }
}

async function replyOnceStored(id, text, slot) {
  if (text === null) return; // (already answered)
  try {
    await storeSaveFiles();
  } catch (err) {
    console.warn('Storing the save failed:', err);
    // A new save that didn't make it isn't listed (one it would have
    // replaced is still there, unharmed).
    try {
      const stored = await savesTx('readonly', (store) => store.getKey(`${slotHex(slot)}.nms`));
      if (!stored) runtime.handle('DELETE', `/api/saves/${encodeURIComponent(String(slot).trim())}`, null);
    } catch (e) { console.warn(e); }
    post({ type: 'response', id, text: JSON.stringify({ status: 507, body: { detail: "The browser couldn't store this save (it may be out of storage space). Delete a save you don't need, or free up space on this device, then try again." } }) });
    return;
  }
  post({ type: 'response', id, text });
}

function handleRequest({ id, method, path, body }, holdReply = false) {
  if (broken) {
    post({ type: 'response', id, text: JSON.stringify({ status: 503, body: { detail: OUT_OF_MEMORY_NOTE } }) });
    return null;
  }
  let text;
  try {
    text = runtime.handle(method, path, body ?? null);
  } catch (err) {
    // handle() answers every Python error itself, so landing here means
    // Python itself crashed.
    crashed(err);
    post({ type: 'response', id, text: JSON.stringify({ status: 503, body: { detail: OUT_OF_MEMORY_NOTE } }) });
    return null;
  }
  if (!holdReply) post({ type: 'response', id, text });
  if (method !== 'GET' || runtime.wants_storing()) markChanged();
  return text;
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

function handleImport({ slot, bytes }) {
  let text;
  try {
    const path = '/tmp/nm-import.bin';
    py.FS.writeFile(path, new Uint8Array(bytes));
    text = runtime.import_save_file(slot, path);
  } catch (err) {
    text = JSON.stringify({ status: 500, body: { detail: String((err && err.message) || err) } });
  }
  markChanged();
  return text;
}

function markChanged() {
  dirty = true;
  clearTimeout(persistTimer);
  persistTimer = setTimeout(persistNow, PERSIST_DELAY_MS);
}

async function persistNow() {
  clearTimeout(persistTimer);
  if (!ready || !dirty || broken) return;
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
    if (ready) enqueue(msg);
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
