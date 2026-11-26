/*
 * Finishes the browser version of NManager after `vite build`
 * (`npm run build` runs both). It adds to dist/:
 *
 *   pyodide/          Python for the browser (downloaded once from the
 *                     official Pyodide site into .pyodide-cache/, or taken
 *                     from the PYODIDE_DIR folder if that's set)
 *   game-files.json   the game's Python code (backend/app)
 *   sw.js             the offline support, with this build's version and
 *                     the list of files to keep offline filled in
 *
 * dist/ is then everything the game needs: GitHub Pages (or any static
 * web host) serves it as-is. See .github/workflows/deploy.yml.
 */
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const PYODIDE_VERSION = '0.26.4';
const PYODIDE_FILES = [
  'pyodide.js',
  'pyodide.asm.js',
  'pyodide.asm.wasm',
  'python_stdlib.zip',
  'pyodide-lock.json',
];

const here = path.dirname(fileURLToPath(import.meta.url));
const dist = path.join(here, 'dist');
const backendApp = path.join(here, '..', 'backend', 'app');

function fail(message) {
  console.error(`\n[build-browser] ${message}\n`);
  process.exit(1);
}

if (!fs.existsSync(path.join(dist, 'index.html'))) fail('Run `vite build` first (dist/index.html is missing).');

// 1. Pyodide ---------------------------------------------------------------
async function pyodideSource() {
  if (process.env.PYODIDE_DIR) return process.env.PYODIDE_DIR;
  const cacheDir = path.join(here, '.pyodide-cache', PYODIDE_VERSION);
  fs.mkdirSync(cacheDir, { recursive: true });
  for (const name of PYODIDE_FILES) {
    const target = path.join(cacheDir, name);
    if (fs.existsSync(target) && fs.statSync(target).size > 0) continue;
    const url = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/${name}`;
    console.log(`[build-browser] downloading ${url}`);
    const res = await fetch(url);
    if (!res.ok) fail(`Couldn't download ${url} (${res.status}).`);
    fs.writeFileSync(target, Buffer.from(await res.arrayBuffer()));
  }
  return cacheDir;
}

const pyodideDir = await pyodideSource();
fs.mkdirSync(path.join(dist, 'pyodide'), { recursive: true });
for (const name of PYODIDE_FILES) {
  const from = path.join(pyodideDir, name);
  if (!fs.existsSync(from)) fail(`Pyodide file missing: ${from}`);
  fs.copyFileSync(from, path.join(dist, 'pyodide', name));
}

// 2. The game's Python code --------------------------------------------------
const gameFiles = {};
function collect(dir, rel) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    if (entry.name === '__pycache__' || entry.name.startsWith('.')) continue;
    const full = path.join(dir, entry.name);
    const relPath = `${rel}/${entry.name}`;
    if (entry.isDirectory()) collect(full, relPath);
    else if (/\.(py|json)$/.test(entry.name)) gameFiles[relPath] = fs.readFileSync(full, 'utf8');
  }
}
collect(backendApp, 'app');
const gameHash = createHash('sha256').update(JSON.stringify(gameFiles)).digest('hex').slice(0, 12);
fs.writeFileSync(path.join(dist, 'game-files.json'), JSON.stringify({ version: gameHash, files: gameFiles }));

// 3. Offline support -----------------------------------------------------------
const precache = [];
function list(dir, rel) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    const full = path.join(dir, entry.name);
    const relPath = rel ? `${rel}/${entry.name}` : entry.name;
    if (entry.isDirectory()) list(full, relPath);
    else if (relPath !== 'sw.js' && !relPath.endsWith('.map')) precache.push(relPath);
  }
}
list(dist, '');
const buildHash = createHash('sha256');
for (const rel of precache) buildHash.update(rel).update(fs.readFileSync(path.join(dist, rel)));
const version = buildHash.digest('hex').slice(0, 12);

const swPath = path.join(dist, 'sw.js');
if (!fs.existsSync(swPath)) fail('dist/sw.js is missing (it should come from public/sw.js).');
let sw = fs.readFileSync(swPath, 'utf8');
const urls = ['./', ...precache.map((rel) => `./${rel}`)];
sw = sw
  .replace(/\/\*NM_VERSION\*\/.*?\/\*END\*\//, `/*NM_VERSION*/${JSON.stringify(version)}/*END*/`)
  .replace(/\/\*NM_PRECACHE\*\/.*?\/\*END\*\//, `/*NM_PRECACHE*/${JSON.stringify(urls)}/*END*/`);
fs.writeFileSync(swPath, sw);

const totalMb = precache.reduce((sum, rel) => sum + fs.statSync(path.join(dist, rel)).size, 0) / 1e6;
console.log(`[build-browser] version ${version}: ${precache.length} files (${totalMb.toFixed(1)} MB) ready in dist/`);
