"use strict";
// The dust network from aheadofthewave.ai's opening, drawn small: points
// scattered along curved threads between nodes on a flattened sphere, turning
// slowly. It gathers once, stops when out of sight, and stands still for
// people who asked for less motion.
window.dust = function (canvas) {
  const ctx = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const small = innerWidth < 760;
  const TINT = ["#ffffff", "#c9bfff", "#a99cf0", "#99dbf7", "#fabadb"];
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

  // One soft glow, drawn once and stamped behind every node.
  const glow = document.createElement("canvas"); glow.width = glow.height = 64;
  const gx = glow.getContext("2d"), gr = gx.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, "rgba(255,255,255,.95)"); gr.addColorStop(.14, "rgba(201,191,255,.5)"); gr.addColorStop(1, "rgba(130,115,235,0)");
  gx.fillStyle = gr; gx.fillRect(0, 0, 64, 64);

  let w = 0, h = 0, raf = 0, begin = 0, last = 0, seen = true;
  function size() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function draw(now) {
    const p = still ? 1 : Math.min(1, (now - begin) / 2200), g = 1 - Math.pow(1 - p, 4);
    const a = still ? .4 : .4 + now * .00007, ca = Math.cos(a), sa = Math.sin(a);
    const R = Math.min(w * .4, h * .44), cx = w / 2, cy = h * .72;
    ctx.clearRect(0, 0, w, h);
    ctx.globalCompositeOperation = "lighter";
    let tint = -1;
    for (const q of pts) {
      const x0 = q.x + q.ox * (1 - g), y = q.y + q.oy * (1 - g), z0 = q.z + q.oz * (1 - g);
      const x = x0 * ca - z0 * sa, z = x0 * sa + z0 * ca, k = 2.6 / (2.6 - z);
      if (q.tint !== tint) ctx.fillStyle = TINT[tint = q.tint];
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
  function stop() { cancelAnimationFrame(raf); raf = 0; io.disconnect(); ro.disconnect(); document.removeEventListener("visibilitychange", wake); }
  begin = performance.now();
  io.observe(canvas); ro.observe(canvas);
  document.addEventListener("visibilitychange", wake);
  wake();
};
