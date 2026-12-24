// Meridio · globe de secours, calculé par le processeur (aucune carte graphique ni WebGL nécessaires).
// Même usage que globe.js : attach, detach, set, focus, dispose.
const D = Math.PI / 180, TAN = Math.tan(15 * D), LIM = 1.1;
const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ll = (lat, lon, r = 1) => { const c = Math.cos(lat * D) * r; return [c * Math.cos(lon * D), Math.sin(lat * D) * r, -c * Math.sin(lon * D)]; };
const step = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const soleil = () => { const d = new Date(), n = (d - Date.UTC(d.getUTCFullYear(), 0, 0)) / 864e5; return ll(-23.44 * Math.cos((2 * Math.PI / 365) * (n + 10)), -15 * (d.getUTCHours() + d.getUTCMinutes() / 60 - 12)); };

async function texture(u) {
  const im = new Image(); im.src = u; await im.decode();
  const c = document.createElement("canvas"); c.width = 2048; c.height = 1024;
  const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(im, 0, 0, 2048, 1024);
  return new Uint32Array(g.getImageData(0, 0, 2048, 1024).data.buffer);
}

export function createGlobe(opts = {}) {
  const canvas = document.createElement("canvas"); canvas.className = "gl-canvas gl2d"; canvas.style.touchAction = "pan-y";
  const ctx = canvas.getContext("2d");
  const buf = document.createElement("canvas"), bx = buf.getContext("2d");
  const overlay = document.createElement("div"); overlay.className = "gl-labels";
  const tip = document.createElement("div"); tip.className = "gl-tip"; tip.setAttribute("role", "status"); overlay.appendChild(tip);
  let day = null, night = null, slot = null, visible = false, raf = 0, last = 0, t = 0, idle = 0, down = null, hover = null, jour = null;
  let W = 0, H = 0, F = 1, N = 0, img = null, nor = null, nd = 0, q = 520, slow = 0;
  let pins = [], arcs = [], cols = [], pays = [], labels = [];
  let dist = 4.2, distT = 4.2, sun = soleil(), sunT = sun;
  const rot = { x: 0, y: 0 }, tgt = { x: 0, y: 0 }, vel = { x: 0, y: 0 };
  let cx = 1, sx = 0, cy = 1, sy = 0;
  const trait = (l) => { const o = []; for (let i = 0; i < l.length; i += 2) o.push(ll(l[i + 1], l[i], 1.002)); return o; };
  const bords = ((opts.geo && opts.geo.b) || []).map(trait);

  const ready = Promise.all([texture(opts.day), texture(opts.night)]).then(([d, n]) => {
    if (d[1024 * 300] === d[1024 * 700 + 90] && d[1024 * 300] === d[1024 * 520 + 400]) return false; // lecture d'image bloquée par le navigateur
    day = d; night = n; draw(); return true;
  }).catch(() => false);

  // écran <- monde : même caméra que la version WebGL
  const world = (p) => { const x = cy * p[0] + sy * p[2], z = -sy * p[0] + cy * p[2]; return [x, cx * p[1] - sx * z, sx * p[1] + cx * z]; };
  const proj = (p) => { const w = world(p), k = F / (dist - w[2]); return [W / 2 + w[0] * k, H / 2 - w[1] * k, w[2] - Math.max(1 / dist, 0)]; };

  function sphere(R) { // image de la Terre, dans un carré N × N
    if (!img || img.width !== N) { buf.width = buf.height = N; img = bx.createImageData(N, N); nor = new Float32Array(N * N * 4); nd = 0; }
    if (Math.abs(nd - dist) > .002) {
      nd = dist; const s = 1 / Math.sqrt(dist * dist - 1);
      for (let j = 0, i = 0; j < N; j++) for (let k = 0; k < N; k++, i += 4) {
        const u = ((k + .5) / N * 2 - 1) * s, v = (1 - (j + .5) / N * 2) * s, a = u * u + v * v + 1, e = dist * dist - a * (dist * dist - 1);
        if (e < 0) { nor[i + 3] = -1; continue; }
        const m = (dist - Math.sqrt(e)) / a, x = u * m, y = v * m, z = dist - m;
        nor[i] = x; nor[i + 1] = y; nor[i + 2] = z;
        nor[i + 3] = Math.pow(1 - Math.min(1, (-u * x - v * y + z) / Math.sqrt(a)), 2.6);
      }
    }
    const out = new Uint32Array(img.data.buffer), [a, b, c] = sun;
    for (let i = 0, k = 0; k < out.length; k++, i += 4) {
      const fr = nor[i + 3]; if (fr < 0) { out[k] = 0; continue; }
      const nx = nor[i], y = cx * nor[i + 1] + sx * nor[i + 2], z0 = -sx * nor[i + 1] + cx * nor[i + 2];
      const x = cy * nx - sy * z0, z = sy * nx + cy * z0;
      const tx = ((Math.atan2(-z, x) / (2 * Math.PI) + .5) * 2048) & 2047, ty = Math.min(1023, (.5 - Math.asin(y > 1 ? 1 : y < -1 ? -1 : y) / Math.PI) * 1024 | 0);
      const d = day[ty * 2048 + tx], l = x * a + y * b + z * c;
      let f = (l + .16) / .36; f = f < 0 ? 0 : f > 1 ? 1 : f; f = f * f * (3 - 2 * f);
      const li = f * (.06 + 1.12 * (l > 0 ? l : 0)) + (1 - f) * .04;
      let r = (d & 255) * li, g = (d >> 8 & 255) * li, bl = (d >> 16 & 255) * li;
      if (f < 1) {
        const n = night[ty * 2048 + tx], nr = n & 255, ng = n >> 8 & 255, nb = n >> 16 & 255; let w = (Math.max(nr, ng, nb) / 255 - .2) / .42;
        w = w < 0 ? 0 : w > 1 ? 1 : w; w = w * w * (3 - 2 * w) * 382 * (1 - f); const e = 1 - f;
        r += w + nr * .2 * e; g += w * .82 + ng * .26 * e; bl += w * .55 + nb * .4 * e;
      }
      let h = (l + .3) / .9; h = h < 0 ? 0 : h > 1 ? 1 : h; const e = fr * (.12 + .8 * h * h * (3 - 2 * h)) * 255;
      r += e * .22; g += e * .5; bl += e;
      out[k] = 0xff000000 | (bl > 255 ? 255 : bl) << 16 | (g > 255 ? 255 : g) << 8 | (r > 255 ? 255 : r);
    }
    bx.putImageData(img, 0, 0);
    ctx.save(); ctx.beginPath(); ctx.arc(W / 2, H / 2, R - .6, 0, 7); ctx.clip(); ctx.imageSmoothingQuality = "high"; ctx.drawImage(buf, W / 2 - R, H / 2 - R, 2 * R, 2 * R); ctx.restore();
  }
  function ligne(l, seuil = 0) { let on = false; for (const p of l) { const s = proj(p); if (s[2] > seuil) { on ? ctx.lineTo(s[0], s[1]) : ctx.moveTo(s[0], s[1]); on = true; } else on = false; } }
  const cache = (p) => { const w = world(p); return w[2] < 1 / dist && Math.hypot(w[0], w[1]) * F / (dist - w[2]) < F / Math.sqrt(dist * dist - 1); }; // derrière la Terre
  function halo(x, y, r, c, a) { const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, c); g.addColorStop(1, "transparent"); ctx.globalAlpha = a; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill(); ctx.globalAlpha = 1; }

  function draw() {
    if (!slot || !day || !W) return;
    cx = Math.cos(rot.x); sx = Math.sin(rot.x); cy = Math.cos(rot.y); sy = Math.sin(rot.y);
    const R = F / Math.sqrt(dist * dist - 1), dpr = canvas.width / W;
    N = Math.max(160, Math.min(q, Math.round(2 * R * dpr)));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    const s = world(sun), ax = W / 2 + s[0] * R * .035, ay = H / 2 - s[1] * R * .035;
    const at = ctx.createRadialGradient(ax, ay, R * .96, ax, ay, R * 1.09); at.addColorStop(0, "rgba(84,168,255,.75)"); at.addColorStop(.35, "rgba(60,130,240,.3)"); at.addColorStop(1, "rgba(40,90,220,0)");
    ctx.fillStyle = at; ctx.beginPath(); ctx.arc(ax, ay, R * 1.09, 0, 7); ctx.fill();
    sphere(R);
    ctx.lineJoin = "round"; ctx.lineWidth = .7; ctx.strokeStyle = "rgba(191,214,255,.2)"; ctx.beginPath(); bords.forEach((l) => ligne(l)); ctx.stroke();
    pays.forEach((p) => { ctx.strokeStyle = p.c; ctx.lineWidth = 1.4; ctx.beginPath(); p.l.forEach((l) => ligne(l)); ctx.stroke(); });
    arcs.forEach((a) => {
      const h = ((t * .2 + a.o) % 1) * 1.4 - .2; let prev = null;
      a.p.forEach((p, i) => { const s = proj(p), vu = !cache(p); if (prev && vu) { const d = i / (a.p.length - 1) - h, tr = RM ? 0 : step(-.28, 0, d) * (1 - step(0, .02, d)); ctx.globalAlpha = .55 + tr * .45; ctx.lineWidth = 1.6 + tr * 1.4; ctx.strokeStyle = tr > .6 ? "#fff" : a.c; ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(s[0], s[1]); ctx.stroke(); } prev = vu ? s : null; });
      ctx.globalAlpha = 1;
    });
    cols.forEach((c) => { c.k += (1 - c.k) * (RM ? 1 : .08); c.tip.p = ll(c.lat, c.lon, 1.06 + c.h * c.k); if (cache(ll(c.lat, c.lon, 1.001))) return; const a = proj(ll(c.lat, c.lon)), b = proj(ll(c.lat, c.lon, 1 + c.h * c.k)); ctx.globalAlpha = .8; ctx.strokeStyle = c.c; ctx.lineWidth = Math.max(3, R * .024); ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); halo(b[0], b[1], R * .05, c.c, .9); });
    pins.forEach((p) => { const s = proj(p.v); p.s = s; if (s[2] <= 0) return; const f = RM ? .5 : (t * .7 + p.o) % 1; halo(s[0], s[1], Math.max(7, R * .042) * (1 + f * 1.1), p.d.c || "#4fd8eb", 1 - f * .8); ctx.fillStyle = p.d.c || "#4fd8eb"; ctx.beginPath(); ctx.arc(s[0], s[1], Math.max(3, R * .013), 0, 7); ctx.fill(); });
    labels.forEach((l) => { const s = proj(l.p); l.el.style.transform = `translate(${s[0].toFixed(1)}px,${s[1].toFixed(1)}px)`; l.el.style.opacity = s[2] > -.06 ? 1 : 0; });
    if (hover) tip.style.transform = `translate(${hover.s[0].toFixed(1)}px,${hover.s[1].toFixed(1)}px)`;
  }

  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (now - last < 30) return; // 30 images par seconde suffisent
    const dt = Math.min(.08, (now - last) / 1000); last = now; t += dt; idle += dt;
    if (!down) {
      const f = dt * 60, k = Math.pow(.92, f); tgt.x += vel.x * f; tgt.y += vel.y * f; vel.x *= k; vel.y *= k;
      if (Math.abs(tgt.x) > LIM) tgt.x += (Math.sign(tgt.x) * LIM - tgt.x) * (1 - Math.pow(.001, dt));
      if (!RM && idle > 5 && !hover) tgt.y += dt * .03 * Math.min(1, (idle - 5) / 2.5);
    }
    const k = RM ? 1 : 1 - Math.pow(.015, dt);
    rot.x += (tgt.x - rot.x) * k; rot.y += (tgt.y - rot.y) * k; dist += (distT - dist) * k;
    const m = sun.map((v, i) => v + (sunT[i] - v) * k), n = Math.hypot(...m); sun = n > .1 ? m.map((v) => v / n) : sunT;
    const a = performance.now(); draw(); const ms = performance.now() - a;
    slow = ms > 24 ? slow + 1 : Math.max(0, slow - 1); if (slow > 6 && q > 240) { q = Math.round(q * .8); slow = 0; } // appareil lent : image allégée
  }
  function loop() { const want = !!slot && visible && !document.hidden; if (want && !raf) { last = performance.now(); raf = requestAnimationFrame(frame); } else if (!want && raf) { cancelAnimationFrame(raf); raf = 0; } }
  const size = () => { if (!slot || !slot.clientWidth) return; W = slot.clientWidth; H = slot.clientHeight; const d = Math.min(devicePixelRatio || 1, 1.5); canvas.width = Math.round(W * d); canvas.height = Math.round(H * d); F = H / 2 / (W < H ? Math.tan(15 * D / Math.max(.62, W / H)) : TAN); draw(); };
  const io = new IntersectionObserver((e) => { visible = e[e.length - 1].isIntersecting; loop(); }), ro = new ResizeObserver(size);
  const horloge = setInterval(() => { if (jour == null) sunT = soleil(); }, 60000);

  function setHover(p) { if (p === hover) return; hover = p; canvas.style.cursor = p ? "pointer" : "grab"; if (p) tip.innerHTML = `<div class="gtip"><b style="color:${esc(p.d.c)}">${esc(p.d.k || "")}</b>${esc(p.d.title)}${p.d.id ? '<span class="gk">Cliquer pour lire</span>' : ""}</div>`; tip.classList.toggle("on", !!p); }
  const vise = (e) => { const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; let b = null, m = 20; pins.forEach((p) => { if (!p.s || p.s[2] <= 0) return; const d = Math.hypot(p.s[0] - x, p.s[1] - y); if (d < m) { m = d; b = p; } }); return b; };
  const appui = (e) => { if (down) return; down = { x: e.clientX, y: e.clientY, id: e.pointerId, moved: 0, t: performance.now() }; vel.x = vel.y = 0; idle = 0; try { canvas.setPointerCapture(e.pointerId); } catch (_) {} };
  const lache = (e) => { if (!down || e.pointerId !== down.id) return; const clic = e.type === "pointerup" && down.moved < 6; down = null; if (clic) { const p = vise(e); if (p && opts.onPick) opts.onPick(p.d); } };
  const bouge = (e) => {
    if (!down) { if (e.pointerType !== "touch") setHover(vise(e)); return; }
    if (e.pointerId !== down.id) return;
    const now = performance.now(), ms = Math.max(8, now - down.t), dx = e.clientX - down.x, dy = e.clientY - down.y; down.t = now; down.x = e.clientX; down.y = e.clientY; down.moved = Math.max(down.moved, Math.abs(dx) + Math.abs(dy)); idle = 0;
    if (e.pointerType === "touch" && Math.abs(dy) > Math.abs(dx)) return;
    tgt.y += dx * .0055; tgt.x += dy * .004 * (Math.abs(tgt.x) > LIM ? .25 : 1); vel.y = dx * .0055 * 16.7 / ms; vel.x = dy * .004 * 16.7 / ms;
  };
  canvas.addEventListener("pointerdown", appui); canvas.addEventListener("pointermove", bouge); canvas.addEventListener("pointerleave", () => setHover(null));
  addEventListener("pointerup", lache); addEventListener("pointercancel", lache); document.addEventListener("visibilitychange", loop);

  const api = {
    canvas, ready,
    focus(lat, lon, d) { tgt.x = lat * D * .9; let y = -Math.PI / 2 - lon * D; while (y - rot.y > Math.PI) y -= 2 * Math.PI; while (rot.y - y > Math.PI) y += 2 * Math.PI; tgt.y = y; if (d) distT = d; idle = 0; },
    attach(s) { if (slot) api.detach(); slot = s; s.append(canvas, overlay); io.observe(s); ro.observe(s); size(); ready.then((ok) => { if (ok && slot === s) { draw(); canvas.classList.add("on"); s.classList.add("live"); } }); },
    detach() { if (!slot) return; io.unobserve(slot); ro.unobserve(slot); slot = null; visible = false; down = null; setHover(null); loop(); },
    set(st = {}) {
      labels.forEach((l) => l.el.remove()); labels = []; setHover(null);
      const etiq = (p, html, cls = "") => { const el = document.createElement("div"); el.className = "gl-lab " + cls; el.innerHTML = html; overlay.appendChild(el); const l = { p, el }; labels.push(l); return l; };
      pays = (st.countries || []).filter((c) => opts.geo && opts.geo.c && opts.geo.c[c.iso]).map((c) => ({ c: c.c, l: opts.geo.c[c.iso].map(trait) }));
      pins = (st.pins || []).map((d) => ({ d, v: ll(d.lat, d.lon, 1.006), o: Math.random() }));
      arcs = (st.arcs || []).map((a, i) => {
        const A = ll(a.a[0], a.a[1], 1.004), B = ll(a.b[0], a.b[1], 1.004), m = A.map((v, j) => v + B[j]), n = Math.hypot(...m) || 1, k = 1.08 + Math.hypot(...A.map((v, j) => v - B[j])) * .2 * (a.k || 1), M = m.map((v) => v / n * k);
        if (a.label) etiq(M.map((v) => v * .98), a.label, "arc");
        return { c: a.c, o: i * .17 % 1, p: Array.from({ length: 41 }, (_, j) => { const u = j / 40; return A.map((v, z) => (1 - u) * (1 - u) * v + 2 * u * (1 - u) * M[z] + u * u * B[z]); }) };
      });
      cols = (st.columns || []).map((c) => ({ ...c, k: 0, tip: etiq(ll(c.lat, c.lon, 1.06), c.label || "", "col") }));
      (st.labels || []).forEach((l) => etiq(ll(l.lat, l.lon, 1.02), l.html, l.cls || ""));
      jour = st.jour ?? null; sunT = jour == null ? soleil() : ll(18, jour - 25);
      if (st.focus) api.focus(...st.focus);
      overlay.appendChild(tip); draw();
    },
    dispose() { api.detach(); clearInterval(horloge); removeEventListener("pointerup", lache); removeEventListener("pointercancel", lache); document.removeEventListener("visibilitychange", loop); canvas.remove(); overlay.remove(); }
  };
  return api;
}
