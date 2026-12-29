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
  const help = el("button", "help", "How it works: watch the video"); help.onclick = openIntro;
  out.push(help);
  nav.replaceChildren(...out);
}

// Clicking the day that is already open changes no hash, so open it directly.
function go(to) { if (location.hash.slice(1) === to) route(to); else location.hash = to; }
function route(to) {
  $("newsBtn").setAttribute("aria-current", ["sources", "briefs"].includes(to) || to.startsWith("data") ? "false" : "page");
  $("sourcesBtn").setAttribute("aria-current", to === "sources" ? "page" : "false");
  $("dataBtn").setAttribute("aria-current", to.startsWith("data") ? "page" : "false");
  $("briefsBtn").setAttribute("aria-current", to === "briefs" ? "page" : "false");
  if (to === "briefs") return openBriefs();
  if (to === "sources") return openSources();
  if (to.startsWith("data")) return openData(to.slice(5));
  return openDay(days.some((d) => d.day === to) ? to : (days[0] || {}).day);
}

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
  const stories = el("div", "stories");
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
    stories.append(s);
  });
  parts.push(stories);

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

// ---- the Briefs page (#briefs): the last ten mornings, on one wave
function openBriefs() {
  const list = [...days].reverse(), page = $("page");   // oldest left, newest right
  drawDays();
  const back = el("button", "back", "← All days"); back.onclick = () => $("app").classList.remove("reading");
  $("app").classList.add("reading");
  document.querySelector(".main").scrollTop = 0;
  if (!list.length) { page.replaceChildren(back, el("h1", "big", "Briefs"), el("p", "briefing", "The first brief appears here after the next morning run.")); return; }
  let at = list.length - 1, redraw = () => {};
  const stage = el("div", "stage"), canvas = el("canvas"), dots = el("div", "dots"), card = el("article", "morning");
  canvas.setAttribute("aria-hidden", "true"); dots.setAttribute("role", "tablist"); dots.setAttribute("aria-label", "The last mornings"); card.setAttribute("role", "tabpanel"); card.id = "morning";
  const part = (d, o) => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", {...o, timeZone: "UTC"});
  function choose(i, focus) {
    at = Math.max(0, Math.min(list.length - 1, i));
    const d = list[at];
    [...dots.children].forEach((b, n) => { b.setAttribute("aria-selected", String(n === at)); b.tabIndex = n === at ? 0 : -1; });
    if (focus) dots.children[at].focus();
    const num = el("p", "num", part(d.day, {day: "numeric"})), side = el("div"), ul = el("ul");
    for (const t of d.titles) ul.append(el("li", null, t));
    const open = el("button", "link"); open.append(el("b", null, "Open this brief"), el("i", null, "→")); open.onclick = () => go(d.day);
    side.append(el("h2", null, part(d.day, {month: "long"})), el("p", "when", part(d.day, {weekday: "long"})), ul, open);
    card.replaceChildren(num, side);
    if (!calm) card.animate([{opacity: .2, transform: "translateY(10px)"}, {opacity: 1, transform: "none"}], {duration: 320, easing: "cubic-bezier(.2,.8,.2,1)"});
    redraw();
  }
  list.forEach((d, i) => {
    const b = el("button", null, part(d.day, {day: "numeric"}));
    b.setAttribute("role", "tab"); b.setAttribute("aria-controls", "morning"); b.setAttribute("aria-label", nice(d.day, true));
    b.onclick = () => choose(i); b.onpointerenter = (e) => { if (e.pointerType === "mouse") choose(i); };
    dots.append(b);
  });
  dots.onkeydown = (e) => { const s = {ArrowLeft: -1, ArrowRight: 1}[e.key]; if (s) { e.preventDefault(); choose(at + s, true); } };
  stage.append(canvas, dots);
  page.replaceChildren(back, el("h1", "big", "Briefs"), el("p", "briefing", list.length > 1 ? `The last ${list.length} mornings. Pick one on the wave.` : "Every morning adds a light to the wave."), stage, card);
  redraw = wave(canvas, list.length, () => at);
  choose(at);
}
$("briefsBtn").onclick = () => go("briefs");

// What kind of source it is, as a small badge on its logo.
const MARKS = {
  "YouTube channel": ["#ff0033", "M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"],
  "X account": ["#000", "M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z"],
  "Bluesky account": ["#1185fe", "M12 10.8c-1.087-2.114-4.046-6.053-6.798-7.995C2.566.944 1.561 1.266.902 1.565.139 1.908 0 3.08 0 3.768c0 .69.378 5.65.624 6.479.815 2.736 3.713 3.66 6.383 3.364.136-.02.275-.039.415-.056-.138.022-.276.04-.415.056-3.912.58-7.387 2.005-2.83 7.078 5.013 5.19 6.87-1.113 7.823-4.308.953 3.195 2.05 9.271 7.733 4.308 4.267-4.308 1.172-6.498-2.74-7.078a8.741 8.741 0 0 1-.415-.056c.14.017.279.036.415.056 2.67.297 5.568-.628 6.383-3.364.246-.828.624-5.79.624-6.478 0-.69-.139-1.861-.902-2.206-.659-.298-1.664-.62-4.3 1.24C16.046 4.748 13.087 8.687 12 10.8Z"],
  "Podcast": ["#8e4ec6", "M19.199 24C19.199 13.467 10.533 4.8 0 4.8V0c13.165 0 24 10.835 24 24h-4.801zM3.291 17.415c1.814 0 3.293 1.479 3.293 3.295 0 1.813-1.485 3.29-3.301 3.29C1.47 24 0 22.526 0 20.71s1.475-3.294 3.291-3.295zM15.909 24h-4.665c0-6.169-5.075-11.245-11.244-11.245V8.09c8.727 0 15.909 7.184 15.909 15.91z"],
  "Articles": ["#eceae4", "M5 3h10l4 4v14H5zM8 9.5h5M8 13h8M8 16.5h8"],
};
function logoOf(s) {
  const box = el("span", "logo"), [bg, d] = MARKS[s.type] || MARKS.Articles;
  if (s.logo) { const i = el("img"); i.src = "/api/logo/" + s.logo; i.alt = ""; i.loading = "lazy"; i.onerror = () => i.replaceWith(el("b", null, s.name.replace("@", "")[0].toUpperCase())); box.append(i); }
  else box.append(el("b", null, s.name.replace("@", "")[0].toUpperCase()));
  const mark = el("span", "mark"), svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); p.setAttribute("d", d);
  if (s.type === "Articles") { p.setAttribute("fill", "none"); p.setAttribute("stroke", "#000"); p.setAttribute("stroke-width", "2"); } else p.setAttribute("fill", "#fff");
  mark.style.background = bg; svg.append(p); mark.append(svg); box.append(mark);
  return box;
}

// ---- the Sources page (#sources)
function ago(day) {
  const n = Math.round((Date.parse(new Date().toISOString().slice(0, 10)) - Date.parse(day)) / 864e5);
  return n <= 0 ? "today" : n === 1 ? "yesterday" : n < 14 ? n + " days ago" : nice(day);
}
async function openSources() {
  const d = await api("/api/sources"), all = d.sources || [];
  drawDays();
  const back = el("button", "back", "← All days"); back.onclick = () => $("app").classList.remove("reading");
  const ok = all.filter((s) => s.status === "Active").length;
  const parts = [back, el("h1", "big", "Sources")];
  if (!all.length) parts.push(el("p", "briefing", "The first check has not finished yet. Look again in a few minutes."));
  else {
    parts.push(el("p", "briefing", `Every morning the agent reads these ${all.length} places before it writes. ${ok} of them published something in the last two weeks.`));
    parts.push(el("p", "when", "Last checked " + new Date(d.checked_at).toLocaleString("en-GB", {weekday: "long", hour: "2-digit", minute: "2-digit"}) + ". They are checked every four hours."));
  }
  // Everyone at a glance: press a logo to go to that source.
  const wall = el("div", "wall");
  all.forEach((s, i) => {
    const b = el("button"); b.append(logoOf(s), el("span", null, s.name.replace(/^@/, "").split(/ [|:"(]|: | on Bluesky/)[0]));
    b.dataset.s = s.status; b.title = `${s.name}, ${s.type}, ${s.status}`;
    b.onclick = () => $("source-" + i).scrollIntoView({behavior: calm ? "auto" : "smooth"});
    wall.append(b);
  });
  if (all.length) parts.push(wall);
  let section = "";
  for (const [i, s] of all.entries()) {
    if (s.section !== section) parts.push(el("h2", null, section = s.section));
    const row = el("article", "story source"), left = el("div"), body = el("div");
    const h = el("h3"), a = el("a", null, s.name); if (safe(s.link)) { a.href = s.link; a.target = "_blank"; a.rel = "noopener"; } h.append(a);
    const st = el("p", "status", s.status); st.dataset.s = s.status;
    row.id = "source-" + i;
    left.append(logoOf(s), h, el("p", "type", s.type), st);
    if (s.latest.length) left.append(el("p", "count", `${s.month}${s.capped ? " or more" : ""} new in the last 30 days`));
    if (s.note) body.append(el("p", "note", s.note));
    if (s.about) body.append(el("p", null, s.about));
    body.append(el("p", "how", s.how));
    if (s.latest.length) {
      const ul = el("ul", "latest");
      for (const x of s.latest) {
        const li = el("li"), l = el("a", null, x.title); if (safe(x.url)) { l.href = x.url; l.target = "_blank"; l.rel = "noopener"; }
        li.append(l, el("span", null, ago(x.date))); ul.append(li);
      }
      body.append(ul);
    }
    row.append(left, body); parts.push(row);
  }
  $("page").replaceChildren(...parts);
  $("app").classList.add("reading");
  document.querySelector(".main").scrollTop = 0;
}
$("sourcesBtn").onclick = () => go("sources");
$("newsBtn").onclick = () => go((days[0] || {}).day || "");

// ---- the Data page (#data, #data/2026-12-28): everything collected, before the summary
async function openData(want) {
  const list = await api("/api/data"), day = list.includes(want) ? want : list[0], page = $("page");
  const back = el("button", "back", "← All days"); back.onclick = () => $("app").classList.remove("reading");
  $("days").replaceChildren(...list.map((d) => {
    const b = el("button", "day", nice(d, true)); b.setAttribute("aria-current", String(d === day));
    b.onclick = () => go("data/" + d); return b;
  }));
  $("app").classList.add("reading");
  document.querySelector(".main").scrollTop = 0;
  if (!day) { page.replaceChildren(back, el("h1", "big", "Data"), el("p", "briefing", "Nothing is kept yet. The next morning run fills this page.")); return; }
  const d = await api("/api/data/" + day), words = d.items.reduce((n, i) => n + i.words, 0), used = d.items.filter((i) => i.used).length;
  const num = (n) => n.toLocaleString("en-GB");
  const parts = [back, el("h1", "big", "Data"),
    el("p", "briefing", `Everything the agent collected on ${nice(day, true)}, exactly as it came in, before any summary: ${num(d.items.length)} items and ${num(words)} words.`)];
  if (used) parts.push(el("p", "when", `${used} of them became news stories that day.`));
  for (const kind of ["Article", "YouTube video", "Bluesky post", "X post"]) {
    const group = d.items.map((x, i) => [x, i]).filter(([x]) => x.kind === kind);
    if (!group.length) continue;
    parts.push(el("h2", null, kind + "s"));
    const box = el("section");
    for (const [x, i] of group) {
      const det = el("details", "more raw"), sum = el("summary"), head = el("span");
      const at = new Date(x.published), facts = [];
      if (!isNaN(at)) facts.push(at.toLocaleString("en-GB", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}));
      facts.push(x.words ? num(x.words) + " words" : "no text could be read");
      const info = el("small", null, facts.join(", "));
      if (x.used) info.append(el("em", null, "In the news"));
      head.append(document.createTextNode(x.title), info); sum.append(head); det.append(sum);
      const body = el("div", "rawtext"); det.append(body);
      det.ontoggle = async () => {
        if (!det.open || body.childElementCount) return;
        body.append(el("p", "empty", "Loading…"));
        const full = await api(`/api/data/${day}/${i}`), out = [];
        if (safe(full.url)) { const a = el("a", "link"); a.href = full.url; a.target = "_blank"; a.rel = "noopener"; a.append(el("b", null, "Open the original on " + new URL(full.url).hostname.replace(/^www\./, "")), el("i", null, "→")); out.push(a); }
        // A transcript arrives as one endless line: break it every few sentences to make it readable.
        for (const p of (full.text || "There is no text for this one.").split(/\n{2,}/)) {
          const bits = p.length > 900 ? p.match(/(?:[^.!?]+[.!?]+["”')\]]*\s*){1,5}|.+$/gs) || [p] : [p];
          bits.forEach((b) => out.push(el("p", null, b.trim())));
        }
        body.replaceChildren(...out);
      };
      box.append(det);
    }
    parts.push(box);
  }
  page.replaceChildren(...parts);
}
$("dataBtn").onclick = () => go("data");

$("promptBtn").onclick = async () => {
  panel("Prompt", [el("p", "empty", "Loading…")]);
  const p = await api("/api/prompt");
  panel("Prompt", [el("pre", "prompt", p.text)]);
};

// ---- the design: each press shows the next one, and this device remembers it
const DESIGNS = [["night", "Night"], ["paper", "Cream"], ["sea", "Sea"]];
let turns = Math.max(0, DESIGNS.findIndex((d) => d[0] === document.documentElement.dataset.look));
function paintLook() {
  const [id, name] = DESIGNS[turns % DESIGNS.length];
  document.documentElement.dataset.look = id;
  document.querySelector('meta[name="theme-color"]').content = LOOKS[id].bar;
  $("lookBtn").lastElementChild.textContent = name;
  $("lookBtn").setAttribute("aria-label", `Design: ${name}. Press for ${DESIGNS[(turns + 1) % DESIGNS.length][1]}.`);
  $("lookBtn").firstElementChild.style.transform = `rotate(${turns * -120}deg)`;
  dispatchEvent(new Event("look"));
}
$("lookBtn").onclick = () => {
  turns++;
  try { localStorage.setItem("look", DESIGNS[turns % DESIGNS.length][0]); } catch (_) {}
  if (calm || !document.startViewTransition) return paintLook();
  // The new design spreads out from the button, like a wave.
  const b = $("lookBtn").getBoundingClientRect(), x = b.left + 22, y = b.top + b.height / 2, r = Math.hypot(Math.max(x, innerWidth - x), innerHeight);
  document.startViewTransition(paintLook).ready.then(() => document.documentElement.animate(
    {clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`]},
    {duration: 650, easing: "cubic-bezier(.4,0,.2,1)", pseudoElement: "::view-transition-new(root)"})).catch(() => {});
};
paintLook();

// ---- notifications
const b64 = (s) => { const p = "=".repeat((4 - (s.length % 4)) % 4); const r = atob((s + p).replace(/-/g, "+").replace(/_/g, "/")); return Uint8Array.from(r, (c) => c.charCodeAt(0)); };
// One switch: press to turn on, press again to turn off, for this device only.
function setSwitch(on, text) {
  // Only values change, never the elements, so the knob can glide.
  const b = $("notifyBtn");
  b.firstElementChild.textContent = text || "Notifications";
  b.lastElementChild.classList.toggle("hide", !!text);
  b.setAttribute("aria-checked", String(!!on));
}
async function notifyState() {
  const btn = $("notifyBtn");
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    // An iPhone allows notifications only once the page is on the Home Screen.
    const iphone = /iPhone|iPad/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    setSwitch(false, iphone ? "Add to Home Screen first" : "Notifications not supported here");
    btn.disabled = true; return;
  }
  const reg = await navigator.serviceWorker.ready;
  setSwitch((await reg.pushManager.getSubscription()) && Notification.permission === "granted");
}
$("notifyBtn").onclick = async () => {
  const btn = $("notifyBtn"), on = btn.getAttribute("aria-checked") === "true";
  const post = (path, body) => api(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (btn.dataset.busy) return;
  btn.dataset.busy = "1";
  setSwitch(!on);   // move at once; the browser and server follow, and it moves back if they refuse
  try {
    const asked = on ? null : await Notification.requestPermission();
    const reg = await navigator.serviceWorker.ready, old = await reg.pushManager.getSubscription();
    if (on) {
      if (old) await Promise.all([post("/api/push/unsubscribe", {endpoint: old.endpoint}), old.unsubscribe()]);
    } else {
      if (asked !== "granted") { setSwitch(false, "Blocked in browser settings"); return; }
      const {key} = await api("/api/push/key");
      await post("/api/push/subscribe", old || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: b64(key)}));
    }
  } catch (e) { if (e.message !== "login") { setSwitch(on, "Did not work, try again"); setTimeout(notifyState, 2500); } }
  finally { delete btn.dataset.busy; }
};

// ---- the welcome video: shown on the first visit, and again from the list of days
function openIntro() {
  const v = $("introVideo"), tall = matchMedia("(max-width:760px) and (orientation:portrait)").matches, name = tall ? "/intro-phone" : "/intro";
  if (!v.src.endsWith(name + ".mp4")) {
    v.poster = name + ".jpg"; v.src = name + ".mp4";
    const t = el("track"); t.kind = "captions"; t.srclang = "en"; t.label = "English"; t.src = "/intro.vtt"; v.replaceChildren(t);
  }
  v.controls = false; $("introPlay").classList.remove("hide"); $("introGo").classList.remove("ready");
  $("app").inert = true; $("intro").classList.remove("hide"); $("introPlay").focus();
}
$("introPlay").onclick = () => { const v = $("introVideo"); $("introPlay").classList.add("hide"); v.controls = true; v.currentTime = 0; v.play().catch(() => {}); };
$("introVideo").onended = () => $("introGo").classList.add("ready");
$("introGo").onclick = () => {
  try { localStorage.setItem("intro", "seen"); } catch (_) {}
  $("introVideo").pause(); $("intro").classList.add("hide"); $("app").inert = false;
};
function firstVisit() {
  // The installed app opens straight on the news: whoever installed it has seen the video.
  if (matchMedia("(display-mode: standalone)").matches || navigator.standalone) return false;
  try { return localStorage.getItem("intro") !== "seen"; } catch (_) { return false; }
}

// ---- start
async function start() {
  try { days = await api("/api/days"); } catch (e) { return; }
  show("app");
  if (firstVisit()) openIntro();
  const want = location.hash.slice(1);
  await route(want);
  if (!want && window.matchMedia("(max-width:760px)").matches) $("app").classList.remove("reading");
  notifyState();
}
window.addEventListener("hashchange", () => route(location.hash.slice(1)));
window.addEventListener("keydown", (e) => { if (e.key === "Escape") $("panel").classList.add("hide"); });
$("loginForm").onsubmit = async (e) => {
  e.preventDefault();
  $("loginErr").textContent = "";
  const r = await fetch("/api/login", {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"}, body: JSON.stringify({password: $("pw").value})});
  if (r.ok) { $("pw").value = ""; start(); } else $("loginErr").textContent = "That password is not right.";
};
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
start();
