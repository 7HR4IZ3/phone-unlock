// Keeps the page on the phone so it opens without waiting for the laptop.
// Every visit also fetches the current version, which is used from the next visit on.
const CACHE = 'page-v1';
const refresh = async () => {
  const res = await fetch('/', { cache: 'no-store' });
  if (res.ok) await (await caches.open(CACHE)).put('/', res.clone());
  return res;
};
self.addEventListener('install', (e) => { self.skipWaiting(); e.waitUntil(refresh()); });
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (e) => {
  if (e.request.mode !== 'navigate' || new URL(e.request.url).pathname !== '/') return;
  const fresh = refresh();
  e.waitUntil(fresh.catch(() => {}));
  e.respondWith(caches.match('/').then((saved) => saved || fresh));
});
