// Grandpa on the phone: a small service worker so the phone can install
// Grandpa as an app and open it without the network.
//
// Only the page's own files are kept (app shell). Chat goes over the live
// connection to the PC and is never cached. When the PC can't be reached the
// cached page still opens and shows Grandpa's own "can't reach your PC" state.
const SHELL = "grandpa-shell-v1";
const FILES = ["index.html", "app.css", "app.js", "icons.js", "markdown.js", "logo.svg",
  "manifest.webmanifest", "icon-192.png", "icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((names) => Promise.all(
    names.filter((n) => n !== SHELL).map((n) => caches.delete(n)))).then(() => self.clients.claim()));
});

// Network first (a new Grandpa version shows at once), the cache when offline.
self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  const name = url.pathname.split("/").pop() || "index.html";
  if (!FILES.includes(name)) return;   // pairing, API: never from the cache
  event.respondWith(
    fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(SHELL).then((c) => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req).then((hit) => hit || caches.match("index.html")))
  );
});
