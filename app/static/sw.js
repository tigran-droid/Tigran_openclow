// Service worker: makes the page installable, keeps its shell for offline
// opening, and shows the morning notification. News itself is never cached.
const SHELL = "aotw-shell-v12";
const FILES = ["/", "/app.js", "/dust.js", "/logo.png", "/inter-normal.woff2", "/instrument-serif-normal.woff2", "/bricolage.woff2", "/plex-mono.woff2", "/manifest.webmanifest", "/icon-192.png", "/icon-512.png"];

self.addEventListener("install", (e) => { e.waitUntil(caches.open(SHELL).then((c) => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== SHELL).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/") || url.pathname.endsWith(".mp4")) return;
  e.respondWith(fetch(e.request).then((r) => { const copy = r.clone(); caches.open(SHELL).then((c) => c.put(e.request, copy)); return r; })
    .catch(() => caches.match(e.request).then((r) => r || caches.match("/"))));
});

self.addEventListener("push", (e) => {
  let m = {title: "AotW News", body: "Your brief is ready.", url: "/"};
  try { m = Object.assign(m, e.data.json()); } catch (_) {}
  e.waitUntil(self.registration.showNotification(m.title, {body: m.body, icon: "/icon-192.png", badge: "/icon-192.png", data: {url: m.url}, tag: "aotw-brief", renotify: true}));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || "/";
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then((list) => {
    for (const c of list) { if ("focus" in c) { c.navigate(url); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
