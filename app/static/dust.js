"use strict";
// How the moving points are drawn in each design: light on black, ink on
// paper, foam on water. `node` sits on the network, `sun` marks a morning.
const LOOKS = {
  night: {mix: "lighter", tint: ["#ffffff", "#c9bfff", "#a99cf0", "#99dbf7", "#fabadb"], line: "#eceae4", bar: "#000000",
    node: [[0, "rgba(255,255,255,.95)"], [.14, "rgba(201,191,255,.5)"], [1, "rgba(130,115,235,0)"]],
    sun: [[0, "#fff"], [.1, "rgba(220,212,255,.85)"], [.35, "rgba(150,135,240,.28)"], [1, "rgba(120,105,230,0)"]]},
  paper: {mix: "source-over", mid: .5, tint: ["#15130f", "#15130f", "#15130f", "#ee3d0f", "#f0e9da"], line: "#15130f", bar: "#e6dccb",
    node: [[0, "#15130f"], [.17, "#15130f"], [.2, "rgba(21,19,15,0)"], [1, "rgba(21,19,15,0)"]],
    sun: [[0, "#ee3d0f"], [.3, "#ee3d0f"], [.33, "rgba(238,61,15,0)"], [1, "rgba(238,61,15,0)"]]},
  sea: {mix: "source-over", tint: ["#ffffff", "#bcd3ff", "#7fb0ff", "#7ff0ff", "#ffd93b"], line: "#ffd93b", bar: "#1650e8",
    node: [[0, "#fff"], [.12, "rgba(255,255,255,.8)"], [.2, "rgba(255,255,255,.18)"], [1, "rgba(255,255,255,0)"]],
    sun: [[0, "#ffd93b"], [.24, "#ffd93b"], [.27, "rgba(255,217,59,.25)"], [1, "rgba(255,217,59,0)"]]},
};
const lookNow = () => LOOKS[document.documentElement.dataset.look] || LOOKS.night;
function stamp(look, kind) {  // drawn once per design, then reused
  const key = kind + "Img";
  if (!look[key]) {
    const c = look[key] = document.createElement("canvas"); c.width = c.height = 96;
    const x = c.getContext("2d"), g = x.createRadialGradient(48, 48, 0, 48, 48, 48);
    look[kind].forEach(([at, colour]) => g.addColorStop(at, colour));
    x.fillStyle = g; x.fillRect(0, 0, 96, 96);
  }
  return look[key];
}
// The dust network from aheadofthewave.ai's opening, drawn small: points
// scattered along curved threads between nodes on a flattened sphere, turning
// slowly. It gathers once, stops when out of sight, and stands still for
// people who asked for less motion.
window.dust = function (canvas) {
  const ctx = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const small = innerWidth < 760;
  let seed = 11;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const spread = () => (rnd() + rnd() + rnd() - 1.5) / 1.5;

  const nodes = Array.from({length: small ? 46 : 70}, () => {
    const u = rnd() * 2 - 1, a = rnd() * Math.PI * 2, r = Math.sqrt(1 - u * u), d = 0.72 + rnd() * 0.28;
    return [r * Math.cos(a) * d, u * d * 0.74, r * Math.sin(a) * d];
  });
  const pts = [];
  const add = (x, y, z, size, light) => {
    const t = rnd();
    pts.push({x, y, z, size, light, tint: t < .42 ? 0 : t < .72 ? 1 : t < .9 ? 2 : t < .96 ? 3 : 4,
              ox: spread() * 2.4, oy: spread() * 1.6, oz: spread() * 2.4});
  };
  const perThread = small ? 24 : 44;
  nodes.forEach((n, i) => {
    for (let k = 0; k < (small ? 14 : 26); k++) add(n[0] + spread() * .035, n[1] + spread() * .035, n[2] + spread() * .035, 1.7, 1.25);
    nodes.map((m, j) => [j, Math.hypot(m[0] - n[0], m[1] - n[1], m[2] - n[2])]).filter((e) => e[0] !== i).sort((a, b) => a[1] - b[1]).slice(0, 4)
      .forEach(([j]) => {
        const m = nodes[j], b = [spread() * .3, spread() * .3, spread() * .3];
        for (let k = 0; k < perThread; k++) {
          const t = rnd(), q = 4 * t * (1 - t), w = .012;
          add(n[0] + (m[0] - n[0]) * t + b[0] * q + spread() * w, n[1] + (m[1] - n[1]) * t + b[1] * q + spread() * w,
              n[2] + (m[2] - n[2]) * t + b[2] * q + spread() * w, 1.15, .95);
        }
      });
  });
  pts.sort((a, b) => a.tint - b.tint);

  let w = 0, h = 0, raf = 0, begin = 0, last = 0, seen = true;
  function size() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function draw(now) {
    const look = lookNow(), glow = stamp(look, "node");
    const p = still ? 1 : Math.min(1, (now - begin) / 2200), g = 1 - Math.pow(1 - p, 4);
    const a = still ? .4 : .4 + now * .00007, ca = Math.cos(a), sa = Math.sin(a);
    const R = Math.min(w * .4, h * .44), cx = w / 2, cy = h * (look.mid || .72);
    ctx.clearRect(0, 0, w, h);
    ctx.globalCompositeOperation = look.mix;
    let tint = -1;
    for (const q of pts) {
      const x0 = q.x + q.ox * (1 - g), y = q.y + q.oy * (1 - g), z0 = q.z + q.oz * (1 - g);
      const x = x0 * ca - z0 * sa, z = x0 * sa + z0 * ca, k = 2.6 / (2.6 - z);
      if (q.tint !== tint) ctx.fillStyle = look.tint[tint = q.tint];
      ctx.globalAlpha = Math.min(1, Math.max(.08, q.light * (.62 + z * .45))) * (.25 + .75 * g);
      const s = q.size * k;
      ctx.fillRect(cx + x * R * k, cy + y * R * k, s, s);
    }
    for (const n of nodes) {
      const x = n[0] * ca - n[2] * sa, z = n[0] * sa + n[2] * ca, k = 2.6 / (2.6 - z), s = R * .17 * k;
      ctx.globalAlpha = g * g * Math.max(.1, .5 + z * .5);
      ctx.drawImage(glow, cx + x * R * k - s / 2, cy + n[1] * R * k - s / 2, s, s);
    }
    ctx.globalAlpha = 1;
  }
  function loop(now) {
    if (!canvas.isConnected) { stop(); return; }
    raf = seen && !document.hidden ? requestAnimationFrame(loop) : 0;
    if (now - last < 30) return;  // about 30 frames a second is enough, and kinder to a phone
    last = now; draw(now);
  }
  const wake = () => { if (!still && !raf && seen && !document.hidden) raf = requestAnimationFrame(loop); };
  const io = new IntersectionObserver((e) => { seen = e[0].isIntersecting; wake(); });
  const ro = new ResizeObserver(() => { size(); draw(performance.now()); });
  const recolour = () => draw(performance.now());
  function stop() { removeEventListener("look", recolour); cancelAnimationFrame(raf); raf = 0; io.disconnect(); ro.disconnect(); document.removeEventListener("visibilitychange", wake); }
  begin = performance.now();
  addEventListener("look", recolour);
  io.observe(canvas); ro.observe(canvas);
  document.addEventListener("visibilitychange", wake);
  wake();
};

// The Briefs page: one wave of the same dust, with a light for every morning.
// `at()` gives the chosen one; the newest rides at the right, on the crest.
window.wave = function (canvas, count, at) {
  const ctx = canvas.getContext("2d"), still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const n = innerWidth < 760 ? 2600 : 6500, bell = () => (Math.random() + Math.random() + Math.random() + Math.random() - 2) / 2;
  const pts = Array.from({length: n}, (_, i) => ({x: Math.random(), d: bell(), s: .7 + Math.random() * .9, a: .25 + Math.random() * .75, tint: Math.floor(i / n * 4), f: Math.random() * 6.28}));
  let w = 0, h = 0, raf = 0, last = 0, seen = true, pos = at(), begin = performance.now();
  // Low and calm on the left, tall on the right.
  const line = (x, t) => h * (.6 - .16 * x) - Math.sin(x * 9.4 - t + .9) * h * (.09 + .2 * x * x);
  const size = () => { const d = Math.min(devicePixelRatio || 1, 2); w = canvas.clientWidth; h = canvas.clientHeight; canvas.width = w * d; canvas.height = h * d; ctx.setTransform(d, 0, 0, d, 0, 0); };
  function draw(now) {
    const look = lookNow(), glow = stamp(look, "sun");
    const t = still ? 0 : now * .00035, g = still ? 1 : 1 - Math.pow(1 - Math.min(1, (now - begin) / 1500), 3);
    pos += (at() - pos) * (still ? 1 : .16);
    ctx.clearRect(0, 0, w, h); ctx.globalCompositeOperation = look.mix;
    let tint = -1;
    for (const p of pts) {
      if (p.x > g) continue;
      const near = Math.max(0, 1 - Math.abs(p.x * count - .5 - pos) / 1.1), wide = h * (.05 + .1 * p.x) * (1 + near * .5);
      if (p.tint !== tint) ctx.fillStyle = look.tint[tint = p.tint];
      ctx.globalAlpha = Math.min(1, p.a * (.42 + near * .6) * (1 - Math.abs(p.d) * .75));
      ctx.fillRect(p.x * w, line(p.x, t) + p.d * wide + Math.sin(t * 3 + p.f) * 2, p.s, p.s);
    }
    for (let i = 0; i < count; i++) {
      const x = (i + .5) / count, on = Math.max(0, 1 - Math.abs(i - pos)), s = 26 + on * 74, y = line(x, t);
      if (x > g) continue;
      if (on > .02) { ctx.globalAlpha = on * .5; ctx.fillStyle = look.line; ctx.fillRect(x * w - .5, y + 8, 1, h - y - 8); }
      ctx.globalAlpha = .55 + on * .45; ctx.drawImage(glow, x * w - s / 2, y - s / 2, s, s);
    }
    ctx.globalAlpha = 1;
  }
  function loop(now) {
    if (!canvas.isConnected) { removeEventListener("look", recolour); cancelAnimationFrame(raf); io.disconnect(); ro.disconnect(); document.removeEventListener("visibilitychange", wake); return; }
    raf = seen && !document.hidden ? requestAnimationFrame(loop) : 0;
    if (now - last < 30) return;
    last = now; draw(now);
  }
  const wake = () => { if (!still && !raf && seen && !document.hidden) raf = requestAnimationFrame(loop); };
  const io = new IntersectionObserver((e) => { seen = e[0].isIntersecting; wake(); }), ro = new ResizeObserver(() => { size(); draw(performance.now()); });
  const recolour = () => draw(performance.now());
  addEventListener("look", recolour);
  io.observe(canvas); ro.observe(canvas); document.addEventListener("visibilitychange", wake); wake();
  return () => { if (still) draw(performance.now()); };
};
