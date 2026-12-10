// Superapp service worker: the app opens without a connection, with the last data it read.
// Only this site's own files are handled; audio streams, logos and the radar go straight to the network.
const VERSION = "superapp-v12";
const SHELL = ["./", "index.html", "tabs.json", "manifest.webmanifest",
  "assets/fonts/newsreader-latin-opsz-normal.woff2", "assets/fonts/newsreader-latin-ext-opsz-normal.woff2",
  "assets/fonts/unifrakturcook-latin-700-normal.woff2", "assets/icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// The page, the tab list and the data: always try the network first (fresh news), keep a copy for offline.
// Fonts, icons and hls.js: from the copy first (they do not change).
self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  const key = url.origin + url.pathname;  // "?v=…" from the refresh button shares one copy
  if (url.pathname.includes("/assets/")) {
    event.respondWith(caches.match(key).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(key, copy)); }
      return res;
    })));
    return;
  }
  event.respondWith(fetch(req).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req.mode === "navigate" ? url.origin + url.pathname.replace(/index\.html$/, "") : key, copy)); }
    return res;
  }).catch(() => caches.match(req.mode === "navigate" ? url.origin + url.pathname.replace(/index\.html$/, "") : key)
    .then((hit) => hit || caches.match(new URL("./", self.location).href))));
});
