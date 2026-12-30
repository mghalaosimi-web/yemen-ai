/* Yemen AI PWA service worker.
 * Only public, same-origin static assets are cached.
 * Authentication and all API traffic always stay network-only.
 */
const CACHE_VERSION = 'yemen-ai-pwa-v3';
const STATIC_CACHE = CACHE_VERSION + '-static';
const APP_SHELL_CACHE = CACHE_VERSION + '-shell';
const STATIC_EXTENSIONS = /\.(?:css|js|mjs|svg|png|jpg|jpeg|webp|woff2?)$/i;
const ENTRY_SHELL_PATH = '/';
const ASSISTANT_SHELL_PATH = '/assistant';

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    // Precache the public entry portal. Omitting credentials prevents role-specific
    // redirects or authenticated responses from entering Cache API.
    const response = await fetch('/', { credentials: 'omit', cache: 'no-store' });
    if (response.ok && response.redirected === false && response.headers.get('content-type')?.includes('text/html')) {
      const cache = await caches.open(APP_SHELL_CACHE);
      await cache.put(ENTRY_SHELL_PATH, response);
    }
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith('yemen-ai-pwa-') && key !== STATIC_CACHE && key !== APP_SHELL_CACHE).map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Never cache API responses, authentication endpoints, or dynamic user data.
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/auth/') || url.pathname === '/login') return;

  // Network-first for public static assets; use cached copies only when offline.
  if (url.pathname.startsWith('/static/') && STATIC_EXTENSIONS.test(url.pathname)) {
    event.respondWith((async () => {
      const cache = await caches.open(STATIC_CACHE);
      try {
        const response = await fetch(request);
        if (response.ok && response.type !== 'opaque') {
          await cache.put(request, response.clone());
        }
        return response;
      } catch (error) {
        const cached = await cache.match(request);
        if (cached) return cached;
        throw error;
      }
    })());
    return;
  }

  // Network-first navigation. Keep the entry portal and public assistant shells separate.
  if (request.mode === 'navigate' && (url.pathname === ENTRY_SHELL_PATH || url.pathname === ASSISTANT_SHELL_PATH)) {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response.ok && response.redirected === false && response.headers.get('content-type')?.includes('text/html')) {
          const cache = await caches.open(APP_SHELL_CACHE);
          await cache.put(url.pathname, response.clone());
        }
        return response;
      } catch {
        const cache = await caches.open(APP_SHELL_CACHE);
        const shell = await cache.match(url.pathname)
          || (url.pathname === ASSISTANT_SHELL_PATH ? await cache.match(ENTRY_SHELL_PATH) : null);
        if (shell) return shell;
        return new Response(
          '<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Yemen AI</title><body style="font-family:system-ui;max-width:36rem;margin:15vh auto;padding:1.5rem;line-height:1.8"><h1>Yemen AI</h1><p>لا يوجد اتصال بالإنترنت حالياً. أعد الاتصال لفتح المحادثات وإرسال الرسائل.</p><p>There is no internet connection. Reconnect to access conversations and send messages.</p></body></html>',
          { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' } }
        );
      }
    })());
  }
});

self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  } else if (data.type === 'CLEAR_PWA_CACHES') {
    event.waitUntil((async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter((key) => key.startsWith('yemen-ai-pwa-'))
          .map((key) => caches.delete(key))
      );
      if (event.ports && event.ports[0]) {
        event.ports[0].postMessage({ cleared: true });
      }
    })());
  }
});
