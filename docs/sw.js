// Offline support: pages and data are fetched fresh when online (so new articles always show),
// and served from the cache when offline. Images, fonts and styles are served from the cache first.
const C = 'archive-v1';
const SHELL = ['/', '/index.html', '/cic-logo.png', '/icon-192.png', '/manifest.json', '/data/index.json', '/data/meta.json'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET') return;
  const own = u.origin === location.origin, fonts = /fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);
  if (!own && !fonts) return;
  const fresh = own && (r.mode === 'navigate' || u.pathname.endsWith('.json') || u.pathname.endsWith('.html') || u.pathname.endsWith('/') || u.pathname.endsWith('.xml'));
  if (fresh) {
    e.respondWith(fetch(r).then(res => { if (res.ok) { const cp = res.clone(); caches.open(C).then(c => c.put(r, cp)); } return res; })
      .catch(() => caches.match(r).then(m => m || caches.match('/'))));
  } else {
    e.respondWith(caches.match(r).then(m => m || fetch(r).then(res => { if (res.ok || res.type === 'opaque') { const cp = res.clone(); caches.open(C).then(c => c.put(r, cp)); } return res; })));
  }
});
