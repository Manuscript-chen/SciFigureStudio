/* Minimal Safe PWA Service Worker for SciFigureStudio v4.0.
 * Network-first for shell assets; never caches /api/* live canvas endpoints.
 */
const CACHE_NAME = "scifigure-shell-v400";
const SHELL_ASSETS = [
  "/",
  "/styles.css",
  "/css/tokens.css",
  "/css/layout.css",
  "/css/components.css",
  "/css/modals.css",
  "/css/mobile.css",
  "/manifest.webmanifest",
  "/icon.svg",
  "/icon-192.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).catch(() => undefined)
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith(
    fetch(req)
      .then((resp) => {
        if (resp && resp.ok && SHELL_ASSETS.includes(url.pathname)) {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => undefined);
        }
        return resp;
      })
      .catch(() => caches.match(req))
  );
});
