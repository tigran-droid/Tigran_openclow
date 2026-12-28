"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const safe = (u) => /^https?:\/\//.test(u || "");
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

function drawDays(current) {
  const nav = $("days");
  nav.replaceChildren(...days.map((d) => {
    const b = el("button", "day");
    b.append(el("b", null, nice(d.day)), el("span", null, d.headline || "Brief"));
    b.setAttribute("aria-current", String(d.day === current));
    b.onclick = () => { location.hash = d.day; };
    return b;
  }));
  if (!days.length) nav.append(el("p", "empty", "The first brief appears here after the next morning run."));
}

async function openDay(day) {
  const page = $("page");
  drawDays(day);
  if (!day) { page.replaceChildren(el("p", "empty", "No brief yet.")); return; }
  const d = await api("/api/day/" + day);
  const back = el("button", "back", "← All days"); back.onclick = () => { $("app").classList.remove("reading"); };
  const title = el("h2", "title"); title.append(document.createTextNode("Good morning, "), el("span", null, "Chris"), document.createTextNode("."));
  const parts = [back, el("div", "date", `${nice(d.day, true)} · sent ${(d.sent_at || "").slice(11)}`), title];
  if (d.briefing) parts.push(el("p", "briefing", d.briefing));
  parts.push(el("div", "label", "Today's news"));
  for (const n of d.news || []) {
    const s = el("article", "story");
    s.append(el("h3", null, n.title), el("p", null, n.summary));
    if (safe(n.url)) { const a = el("a", null, new URL(n.url).hostname.replace(/^www\./, "") + " →"); a.href = n.url; a.target = "_blank"; a.rel = "noopener"; s.append(a); }
    parts.push(s);
  }
  const more = (name, texts) => {
    texts = texts.filter(Boolean);
    if (!texts.length) return;
    const det = el("details", "more"); det.append(el("summary", null, name), ...texts.map((t) => el("pre", null, t)));
    parts.push(det);
  };
  if ((d.posts || []).length || d.article || d.ideas) parts.push(el("div", "label", "Content for you"));
  more("LinkedIn posts", d.posts || []);
  more("Article", [d.article]);
  more("Blog ideas", [d.ideas]);
  page.replaceChildren(...parts);
  $("app").classList.add("reading");
  document.querySelector(".main").scrollTop = 0;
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
    if (s.paused) h.append(el("span", "paused", "paused, no X provider yet"));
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
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) { btn.textContent = "Notifications not supported here"; btn.disabled = true; return; }
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  btn.textContent = sub && Notification.permission === "granted" ? "Notifications on ✓" : "Turn on notifications";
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
  openDay(days.some((d) => d.day === want) ? want : (days[0] || {}).day);
  if (!want && window.matchMedia("(max-width:760px)").matches) $("app").classList.remove("reading");
  notifyState();
}
window.addEventListener("hashchange", () => openDay(location.hash.slice(1)));
$("loginForm").onsubmit = async (e) => {
  e.preventDefault();
  $("loginErr").textContent = "";
  const r = await fetch("/api/login", {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"}, body: JSON.stringify({password: $("pw").value})});
  if (r.ok) { $("pw").value = ""; start(); } else $("loginErr").textContent = "That password is not right.";
};
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
start();
