// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// The app itself is kept on the phone and opens from there, with or without a connection. A new
// version is fetched whole in the background, and used when the app has been closed or its button is tapped. Names,
// answers and settings are not here but in the phone's database (store.js), and stay as they are.
const CACHE = 'navnefinder-__BUILD__';
const SHELL = ['/', '/app.js', '/crypto.js', '/logic.js', '/look.js', '/place.js', '/qr.js', '/store.js', '/style.css', '/icon.svg', '/icon-192.png', '/manifest.webmanifest'];

self.addEventListener('install', (e) => {
  // straight to the server, past this file: what is sent while the page is being left is lost otherwise
  e.addRoutes?.({ condition: { requestMethod: 'POST' }, source: 'network' });
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL.map((path) => new Request(path, { cache: 'reload' })))));
});
self.addEventListener('message', (e) => { if (e.data === 'go') self.skipWaiting(); });
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || !SHELL.includes(url.pathname)) return;
  e.respondWith(caches.open(CACHE).then((c) => c.match(url.pathname)).then((kept) => kept || fetch(e.request)));
});
