/// <reference types="@sveltejs/kit" />
/// <reference no-default-lib="true"/>
/// <reference lib="esnext" />
/// <reference lib="webworker" />
import { base, build, files, version } from '$service-worker';
import { APP_NAME } from '$lib/brand';

const sw = self as unknown as ServiceWorkerGlobalScope;
const CACHE = `ptaspoly-${version}`;
// App shell: built JS/CSS and static files. API responses are never cached.
const ASSETS = [...build, ...files.filter((f) => !f.endsWith('.png') || f.includes('icon-192'))];

sw.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => sw.skipWaiting()));
});

sw.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => sw.clients.claim())
  );
});

sw.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== sw.location.origin || url.pathname.startsWith(`${base}/api`)) return;
  if (ASSETS.includes(url.pathname)) {
    event.respondWith(caches.match(req).then((hit) => hit ?? fetch(req)));
    return;
  }
  // navigations: network first, fall back to the cached SPA shell when offline
  if (req.mode === 'navigate') {
    event.respondWith(fetch(req).catch(async () => (await caches.match(`${base}/`)) ?? Response.error()));
  }
});

type PushPayload = { title: string; body: string; url?: string; tag?: string };

sw.addEventListener('push', (event) => {
  let data: PushPayload = { title: APP_NAME, body: '' };
  try {
    data = event.data?.json() ?? data;
  } catch {
    data.body = event.data?.text() ?? '';
  }
  event.waitUntil(
    sw.registration.showNotification(data.title, {
      body: data.body,
      tag: data.tag,
      icon: `${base}/icons/icon-192.png`,
      badge: `${base}/icons/icon-192.png`,
      data: { url: data.url ?? `${base}/` }
    })
  );
});

sw.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const target = new URL(event.notification.data?.url ?? `${base}/`, sw.location.origin);
  // only open URLs inside the app
  const url = target.origin === sw.location.origin && target.pathname.startsWith(base) ? target.href : `${base}/`;
  event.waitUntil(
    sw.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ('focus' in client) {
          (client as WindowClient).navigate(url).catch(() => {});
          return (client as WindowClient).focus();
        }
      }
      return sw.clients.openWindow(url);
    })
  );
});
