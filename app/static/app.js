"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const safe = (u) => /^https?:\/\//.test(u || "");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let days = [];

async function api(path, opts) {
  const r = await fetch(path, Object.assign({credentials: "same-origin"}, opts));
  if (r.status === 401) { show("login"); throw new Error("login"); }
  return r.json();
}

function show(which) {
  $("login").classList.toggle("hide", which !== "login");
  $("app").classList.toggle("hide", which !== "app");
}

function nice(day, long) {
  const d = new Date(day + "T00:00:00Z");
  return d.toLocaleDateString("en-GB", long ? {weekday: "long", day: "numeric", month: "long", timeZone: "UTC"} : {weekday: "short", day: "numeric", month: "short", timeZone: "UTC"});
}

// Left side: every day, and under the open day its stories.
function drawDays(current, stories) {
  const nav = $("days"), out = [];
  for (const d of days) {
    const b = el("button", "day", nice(d.day, true));
    b.setAttribute("aria-current", String(d.day === current));
    b.onclick = () => go(d.day);
    out.push(b);
    if (d.day === current && stories && stories.length) {
      const ul = el("ul", "toc");
      stories.forEach((n, i) => {
        const li = el("li"), t = el("button", null, n.title);
        t.onclick = () => { $("app").classList.add("reading"); $("story-" + i).scrollIntoView({behavior: calm ? "auto" : "smooth"}); };
        li.append(t); ul.append(li);
      });
      out.push(ul);
    }
  }
  if (!days.length) out.push(el("p", "empty", "The first brief appears here after the next morning run."));
  nav.replaceChildren(...out);
}

// Clicking the day that is already open changes no hash, so open it directly.
function go(day) { if (location.hash.slice(1) === day) openDay(day); else location.hash = day; }

async function openDay(day) {
  const page = $("page");
  if (!day) { drawDays(); page.replaceChildren(el("p", "empty", "No brief yet.")); return; }
  const d = await api("/api/day/" + day), news = d.news || [];
  drawDays(day, news);
  const back = el("button", "back", "← All days"); back.onclick = () => $("app").classList.remove("reading");

  const hero = el("section", "hero"), h = el("h1"), canvas = el("canvas");
  canvas.setAttribute("aria-hidden", "true");
  h.append(el("span", "a", "Good morning, "), el("span", "b", "Chris"), el("span", "c", day === days[0].day ? "here is your news." : "here is what happened."));
  hero.append(canvas, h);
  const parts = [back, hero, el("p", "when", nice(d.day, true) + ", sent at " + (d.sent_at || "").slice(11))];
  if (d.briefing) parts.push(el("p", "briefing", d.briefing));

  parts.push(el("h2", null, "The news"));
  news.forEach((n, i) => {
    const s = el("article", "story"), body = el("div");
    s.id = "story-" + i;
    body.append(el("p", null, n.summary));
    if (safe(n.url)) {
      const a = el("a", "link"); a.href = n.url; a.target = "_blank"; a.rel = "noopener";
      a.append(el("b", null, "Open the source on " + new URL(n.url).hostname.replace(/^www\./, "")), el("i", null, "→"));
      body.append(a);
    }
    s.append(el("h3", null, n.title), body);
    parts.push(s);
  });

  const drafts = el("section");
  const more = (name, texts) => {
    texts = texts.filter(Boolean);
    if (!texts.length) return;
    const det = el("details", "more"); det.append(el("summary", null, name), ...texts.map((t) => el("pre", null, t)));
    drafts.append(det);
  };
  more("LinkedIn posts", d.posts || []);
  more("Article", [d.article]);
  more("Blog ideas", [d.ideas]);
  if (drafts.childElementCount) parts.push(el("h2", null, "Written for you"), drafts);

  page.replaceChildren(...parts);
  $("app").classList.add("reading");
  document.querySelector(".main").scrollTop = 0;
  dust(canvas);
}

function panel(title, nodes) {
  $("panelTitle").textContent = title;
  $("panelBody").replaceChildren(...nodes);
  $("panel").classList.remove("hide");
}
$("panelClose").onclick = () => $("panel").classList.add("hide");
$("panel").onclick = (e) => { if (e.target === $("panel")) $("panel").classList.add("hide"); };

$("sourcesBtn").onclick = async () => {
  panel("Sources", [el("p", "empty", "Loading…")]);
  const list = await api("/api/sources");
  const box = el("div", "src");
  for (const s of list) {
    const h = el("h4", null, s.name);
    if (s.paused) h.append(el("span", null, "Paused until there is a new X provider"));
    box.append(h);
    for (const link of s.links) {
      if (!safe(link)) continue;
      const a = el("a", null, link.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")); a.href = link; a.target = "_blank"; a.rel = "noopener";
      box.append(a);
    }
  }
  panel("Sources", [box]);
};

$("promptBtn").onclick = async () => {
  panel("Prompt", [el("p", "empty", "Loading…")]);
  const p = await api("/api/prompt");
  panel("Prompt", [el("pre", "prompt", p.text)]);
};

// ---- notifications
const b64 = (s) => { const p = "=".repeat((4 - (s.length % 4)) % 4); const r = atob((s + p).replace(/-/g, "+").replace(/_/g, "/")); return Uint8Array.from(r, (c) => c.charCodeAt(0)); };
async function notifyState() {
  const btn = $("notifyBtn");
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) { btn.textContent = "Notifications not supported here"; btn.disabled = true; btn.classList.add("on"); return; }
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  btn.textContent = sub && Notification.permission === "granted" ? "Notifications on" : "Turn on notifications";
  btn.classList.toggle("on", !!sub);
}
$("notifyBtn").onclick = async () => {
  const btn = $("notifyBtn");
  try {
    if ((await Notification.requestPermission()) !== "granted") { btn.textContent = "Notifications blocked in the browser"; return; }
    const reg = await navigator.serviceWorker.ready;
    const {key} = await api("/api/push/key");
    const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: b64(key)}));
    await api("/api/push/subscribe", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(sub)});
    await notifyState();
  } catch (e) { if (e.message !== "login") btn.textContent = "Could not turn on, try again"; }
};

// ---- start
async function start() {
  try { days = await api("/api/days"); } catch (e) { return; }
  show("app");
  const want = location.hash.slice(1);
  await openDay(days.some((d) => d.day === want) ? want : (days[0] || {}).day);
  if (!want && window.matchMedia("(max-width:760px)").matches) $("app").classList.remove("reading");
  notifyState();
}
window.addEventListener("hashchange", () => { const d = location.hash.slice(1); if (days.some((x) => x.day === d)) openDay(d); });
window.addEventListener("keydown", (e) => { if (e.key === "Escape") $("panel").classList.add("hide"); });
$("loginForm").onsubmit = async (e) => {
  e.preventDefault();
  $("loginErr").textContent = "";
  const r = await fetch("/api/login", {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"}, body: JSON.stringify({password: $("pw").value})});
  if (r.ok) { $("pw").value = ""; start(); } else $("loginErr").textContent = "That password is not right.";
};
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
start();
