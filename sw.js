/* Rail Baron: Train Empire — Service Worker (railbaron-v3) */
const CACHE_NAME = 'railbaron-v3';
const THREE_URL = 'https://cdnjs.cloudflare.com/ajax/libs/three.js/0.160.0/three.min.js';

// Precache app shell + World 1 (eager) assets only; World 2 lazy GLBs cache on first fetch.
const APP_SHELL = [
  './',
  './index.html',
  './manifest.json',
  './icon.png',
  './icon-192.png',
  './icon-512.png',
  THREE_URL,
  './assets/locomotive_steam.glb',
  './assets/locomotive_freight.glb',
  './assets/locomotive_diesel.glb',
  './assets/wagon_flat.glb',
  './assets/wagon_box.glb',
  './assets/wagon_tank.glb',
  './assets/tree.glb',
  './assets/bridge.glb',
  './assets/rock.glb',
  './assets/cactus.glb',
  './assets/fence.glb',
  './assets/street_lamp.glb',
  './assets/car.glb',
  './assets/Textures/colormap_train.png',
  './assets/Textures/colormap_town.png',
  './assets/Textures/colormap_car.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    // Cache assets individually so a single missing optional asset never breaks install
    await Promise.allSettled(APP_SHELL.map(async (url) => {
      try {
        const req = url.startsWith('http')
          ? new Request(url, { mode: 'cors', credentials: 'omit' })
          : new Request(url);
        const resp = await fetch(req);
        if (resp && resp.ok) {
          await cache.put(url, resp);
        }
      } catch (e) {
        // Ignore transient offline/missing item during install
      }
    }));
    // Safe update flow: wait until user taps "New version available, tap to reload"
  })());
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(req, { ignoreSearch: req.mode === 'navigate' });
    if (cached) return cached;

    try {
      const resp = await fetch(req);
      if (resp && resp.ok && (resp.type === 'basic' || resp.type === 'cors')) {
        cache.put(req, resp.clone()).catch(() => {});
      }
      return resp;
    } catch (err) {
      if (req.mode === 'navigate') {
        const shell = await cache.match('./index.html') || await cache.match('./');
        if (shell) return shell;
      }
      return new Response('', { status: 504, statusText: 'Offline' });
    }
  })());
});
