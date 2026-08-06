// Service Worker for 运动系统面板 PWA
const CACHE_NAME = 'motion-panel-v1';
const ASSETS = [
  '/',
  '/index.html',
  '/system_panel_prototype.html',
  '/history_dashboard.html',
  '/achievement_panel.html',
  '/auth_pages.html',
  '/manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS))
  );
});

self.addEventListener('fetch', (event) => {
  event.respondWith(
    caches.match(event.request).then((response) => response || fetch(event.request))
  );
});
