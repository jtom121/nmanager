/*
 * NManager's offline support (a "service worker").
 *
 * The first time the game is opened, this downloads every file the game
 * needs -- the app, Pyodide (Python for the browser) and the game's Python
 * code -- into the browser's offline cache. From then on the game loads
 * from that cache, with or without a connection.
 *
 * Updates: build-browser.mjs fills in VERSION and the file list below each
 * time the game is built. When a new version is published, the browser
 * notices this file changed, downloads the new version in the background,
 * and the app shows an "Update now" banner; tapping it switches over.
 */

const VERSION = /*NM_VERSION*/'dev'/*END*/;
const PRECACHE = /*NM_PRECACHE*/[]/*END*/;

const CACHE = `nmanager-${VERSION}`;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) =>
      // Pyodide's files and the app's fingerprinted files (assets/) never
      // change under the same name, so the copies the browser just
      // downloaded can be reused; everything else is fetched fresh.
      cache.addAll(PRECACHE.map((url) => new Request(url, {
        cache: /^\.\/(pyodide|assets)\//.test(url) ? 'default' : 'reload',
      }))),
    ),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => key.startsWith('nmanager-') && key !== CACHE)
          .map((key) => caches.delete(key)),
      ))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'skip-waiting') self.skipWaiting();
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);

  if (url.origin !== self.location.origin) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    // Opening the app (any page): the cached app page.
    if (request.mode === 'navigate') {
      const page = await cache.match('./index.html') || await cache.match('./');
      if (page) return page;
    }
    const hit = await cache.match(request, { ignoreSearch: true });
    if (hit) return hit;
    return fetch(request);
  })());
});
