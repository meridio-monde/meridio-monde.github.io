{
const main = document.getElementById("contenu");
const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
let PAGES = {};
let anchor = null;
let G = null, gReady = null, ios = [];

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const INDISPO = `<div class="wrap pgh" style="min-height:50vh"><p class="eyebrow">Bientôt</p><h1>Cette page arrive bientôt</h1><p class="lede">La recherche, le quiz, les comptes lecteurs et l'espace rédaction sont en préparation. En attendant, le fil des dépêches est mis à jour chaque matin.</p><p><a class="btn" href="#fil">Voir le fil du jour</a> <a class="btn" href="#une">Retour à la une</a></p></div>`;

// ---------- globe 3D (moteur partagé, imagerie NASA) ----------
function engine() {
  if (gReady) return gReady;
  gReady = (async () => {
    const opts = { day: "tex/day.jpg", night: "tex/night.jpg", onLost: relance, onPick: (p) => { if (p.id) go("a-" + p.id); } };
    opts.geo = await fetch("data/geo3d.json").then((r) => r.json()).catch(() => null);
    if (!simple) try { // 1. carte graphique (WebGL)
      const c = document.createElement("canvas"), gl = c.getContext("webgl2") || c.getContext("webgl");
      if (!gl) throw new Error("WebGL absent");
      const ext = gl.getExtension("WEBGL_lose_context"); if (ext) ext.loseContext(); // libère l'essai
      const m = await Promise.race([import("./globe.js"), new Promise((_, non) => setTimeout(() => non(new Error("trop long")), 12000))]);
      return (G = m.createGlobe(opts));
    } catch (e) { console.info("Globe sans carte graphique :", e.message); simple = true; }
    try { return (G = (await import("./globe2d.js")).createGlobe(opts)); } // 2. calcul par le processeur
    catch (e) { console.warn("Globe indisponible", e); gReady = null; return null; }
  })();
  return gReady;
}
let simple = false, pertes = 0;
function relance() { if (G) G.dispose(); G = null; gReady = null; if (++pertes > 1) simple = true; mountGlobe(main); }
function mountGlobe(root) {
  const slot = root.querySelector(".gslot[data-state]");
  if (G) G.detach();
  if (!slot) return;
  (window.requestIdleCallback || ((f) => setTimeout(f, 120)))(() => engine().then((g) => {
    if (!g || !slot.isConnected) return;
    g.attach(slot); g.set(JSON.parse(slot.dataset.state));
  }));
}

// ---------- graphiques ----------
const fmtN = (v) => v.toLocaleString("fr-FR", { maximumFractionDigits: Math.abs(v) < 2 ? 4 : 2 });
const unitS = (u) => (u === "%" ? " %" : u.startsWith("$") ? " $" : "");
const fmtD = (s) => new Date(s.length === 10 ? s + "T12:00:00" : s).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
function chart(fig) {
  const c = JSON.parse(fig.dataset.chart), svg = fig.querySelector("svg"), tip = fig.querySelector(".tip");
  const draw = () => {
    const w = svg.clientWidth || 600, h = 260, L = 46, R = 14, T = 14, B = 30;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    const all = c.series.flatMap((s) => s.points);
    if (!all.length) return;
    const ts = all.map((p) => +new Date(p.t)), t0 = Math.min(...ts), t1 = Math.max(...ts);
    let lo = Math.min(...all.map((p) => p.v), c.ref ?? Infinity), hi = Math.max(...all.map((p) => p.v));
    const pad = (hi - lo) * 0.15 || 1; lo = Math.max(0, lo - pad); hi += pad;
    const X = (d) => L + ((w - L - R) * (+new Date(d) - t0)) / (t1 - t0 || 1);
    const Y = (v) => T + (h - T - B) * (1 - (v - lo) / (hi - lo));
    let g = "";
    for (let k = 0; k <= 4; k++) { const v = lo + ((hi - lo) * k) / 4; g += `<line x1="${L}" x2="${w - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="rgba(142,156,180,.14)"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end" fill="#8e9cb4" font-size="11">${v.toLocaleString("fr-FR", { maximumFractionDigits: c.unit === "pts" ? 0 : hi - lo < 0.5 ? 3 : 1 })}</text>`; }
    const sorted = [...all].sort((a, b) => +new Date(a.t) - +new Date(b.t));
    g += `<text x="${L}" y="${h - 8}" fill="#8e9cb4" font-size="11">${fmtD(sorted[0].t)}</text><text x="${w - R}" y="${h - 8}" text-anchor="end" fill="#8e9cb4" font-size="11">${fmtD(sorted[sorted.length - 1].t)}</text>`;
    if (c.ref != null) g += `<line x1="${L}" x2="${w - R}" y1="${Y(c.ref)}" y2="${Y(c.ref)}" stroke="#f2c14e" stroke-dasharray="4 4"/><text x="${w - R}" y="${Y(c.ref) - 6}" text-anchor="end" fill="#f2c14e" font-size="11">objectif ${c.ref} %</text>`;
    g += c.series.map((s) => { let d = ""; s.points.forEach((p, i) => { const x = X(p.t), y = Y(p.v); d += i === 0 ? `M${x},${y}` : c.step ? `H${x}V${y}` : `L${x},${y}`; });
      return `<path class="ln" d="${d}" fill="none" stroke="${s.color}" stroke-width="2.4" stroke-linejoin="round"/>` + (c.step || s.points.length > 40 ? "" : s.points.map((p) => `<circle cx="${X(p.t)}" cy="${Y(p.v)}" r="3.5" fill="${s.color}"/>`).join("")); }).join("");
    svg.innerHTML = g + `<line class="cur" y1="${T}" y2="${h - B}" stroke="rgba(237,242,248,.35)" opacity="0"/>`;
    svg.querySelectorAll(".ln").forEach((p) => p.style.setProperty("--len", String(Math.ceil(p.getTotalLength()))));
    const cur = svg.querySelector(".cur");
    svg.onpointermove = (e) => {
      const r = svg.getBoundingClientRect(), mx = e.clientX - r.left; let best = null, bd = 1e9;
      all.forEach((p) => { const dd = Math.abs(X(p.t) - mx); if (dd < bd) { bd = dd; best = p; } });
      if (!best) return; const bx = X(best.t);
      cur.setAttribute("x1", bx); cur.setAttribute("x2", bx); cur.setAttribute("opacity", "1");
      const vals = c.series.map((s) => { let v = null; s.points.forEach((p) => { if (+new Date(p.t) <= +new Date(best.t)) v = p.v; }); return v == null ? "" : `<span style="color:${s.color}">${esc(s.name)} ${fmtN(v)}${unitS(c.unit)}</span>`; }).filter(Boolean).join(" · ");
      tip.innerHTML = `${fmtD(best.t)}<br>${vals}`; tip.style.left = bx + "px"; tip.style.top = "80px"; tip.style.opacity = 1;
    };
    svg.onpointerleave = () => { tip.style.opacity = 0; cur.setAttribute("opacity", "0"); };
  };
  draw();
  const ro = new ResizeObserver(draw); ro.observe(svg); ios.push(ro);
  if (RM) fig.classList.add("vis");
  else { const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { fig.classList.add("vis"); io.disconnect(); } }), { threshold: 0.3 }); io.observe(fig); ios.push(io); }
}

// ---------- rubriques : filtres, bascule macro ----------
function filters(root) {
  const list = root.querySelector("#rlist");
  const chips = root.querySelectorAll(".chip[data-sub]");
  if (!list || !chips.length) return;
  chips.forEach((b) => b.onclick = () => {
    const sub = b.dataset.sub; let n = 0;
    chips.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    list.querySelectorAll(":scope > [data-subs]").forEach((it) => { const show = !sub || JSON.parse(it.dataset.subs).includes(sub); it.hidden = !show; if (show) n++; });
    let empty = list.querySelector(".empty");
    if (!n && !empty) { empty = document.createElement("p"); empty.className = "empty"; empty.textContent = "Aucun article dans cette sous-thématique pour le moment."; list.append(empty); }
    if (empty) empty.hidden = n > 0;
  });
}
function macro(root) {
  const ui = root.querySelector(".macro-ui");
  if (!ui) return;
  const modes = JSON.parse(ui.dataset.modes), pins = JSON.parse(ui.dataset.pins);
  const slot = root.querySelector(".gslot");
  ui.querySelectorAll(".chip[data-mode]").forEach((b) => b.onclick = () => {
    const k = b.dataset.mode, m = modes[k];
    ui.querySelectorAll(".chip[data-mode]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    ui.querySelector(".macro-src").textContent = `Source : ${m.src}.`;
    ui.querySelector("thead th").textContent = m.titre;
    ui.querySelector("tbody").innerHTML = m.v.map((x) => `<tr><td>${esc(x[0])}</td><td><b>${fmtN(x[3])} ${esc(m.u)}</b></td></tr>`).join("");
    const max = Math.max(...m.v.map((x) => x[3]), 0.01);
    const st = { pins, columns: m.v.map((x) => ({ lat: x[1], lon: x[2], h: 0.04 + (0.26 * Math.max(0, x[3])) / max, c: k === "taux" ? "#3d6bff" : "#4fd8eb", label: `<span>${esc(x[0])}<b>${fmtN(x[3])} ${esc(m.u)}</b></span>` })), focus: [40, 20, 4.3] };
    if (slot) slot.dataset.state = JSON.stringify(st);
    if (G) G.set(st);
  });
}
let fT = 0;
function focusArea(root) {
  const a = root.querySelector(".une3");
  if (!a) return;
  a.addEventListener("pointerleave", () => clearTimeout(fT));
  a.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "mouse") return;
    const el = e.target.closest("[data-lat]");
    clearTimeout(fT);
    if (!el) return;
    fT = setTimeout(() => {
      const s = document.querySelector(".intro .gslot");
      if (!G || !s || s.getBoundingClientRect().bottom < 0) return;
      G.focus(Number(el.dataset.lat), Number(el.dataset.lon), 4.5);
    }, 140);
  });
}
const STAGGER = ".nums, .une3 .c1, .une3 .c3, .une3 .pair, .tools, .brv, .ag, .relg, .five, .keyf, .srcs";
const delay = (i) => Math.round(38 * Math.min(i, 8) ** 0.85);
function motion(root) {
  root.querySelectorAll(STAGGER).forEach((c) => { c.classList.add("stg"); [...c.children].forEach((el, i) => el.style.setProperty("--d", delay(i) + "ms")); });
  const els = root.querySelectorAll(".rv, .stg");
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("vis"); io.unobserve(e.target); } }), { threshold: 0.1, rootMargin: "0px 0px -6% 0px" });
  els.forEach((e) => io.observe(e)); ios.push(io);
}
const pars = () => document.querySelectorAll("[data-par]");
let praf = 0;
addEventListener("scroll", () => {
  if (RM || praf) return;
  praf = requestAnimationFrame(() => {
    praf = 0;
    const h = innerHeight;
    pars().forEach((el) => { const r = el.parentElement.getBoundingClientRect(); if (r.bottom < 0 || r.top > h) return; el.style.transform = `translate3d(0,${((r.top + r.height / 2 - h / 2) * -Number(el.dataset.par)).toFixed(1)}px,0)`; });
  });
}, { passive: true });

// ---------- navigation ----------
document.addEventListener("click", (e) => { const a = e.target.closest("a[data-anchor]"); if (a) anchor = a.dataset.anchor; });
document.addEventListener("submit", (e) => e.preventDefault());
let firstRoute = true, current = null;
const fileOf = (id) => (id === "une" ? "./" : id + ".html");
// Page demandée : ancien lien « #page », sinon adresse « /page.html ».
function currentId() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (PAGES[h] || h === "indispo") return h;
  const f = location.pathname.split("/").pop().replace(/\.html$/, "");
  return PAGES[f] ? f : f === "" || f === "index" ? "une" : document.body.dataset.page || "une";
}
function go(id) {
  if (id !== current) history.pushState(null, "", fileOf(id));
  route();
}
function nav() { // retour, avance, ancien lien « #page », ancre interne
  const h = decodeURIComponent(location.hash.slice(1));
  if (currentId() !== current) route();
  else if (PAGES[h]) history.replaceState(null, "", fileOf(h));
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[href]");
  if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target === "_blank") return;
  const m = /^(?:\.\/|([a-z0-9-]+)\.html)$/.exec(a.getAttribute("href"));
  const id = m && (m[1] || "une");
  if (!id || !PAGES[id]) return;
  e.preventDefault();
  go(id);
});
function route() {
  const id = currentId();
  const inner = decodeURIComponent(location.hash.slice(1));
  if (PAGES[inner]) history.replaceState(null, "", fileOf(inner));
  else if (firstRoute && inner && inner !== "indispo") anchor = inner;
  current = id;
  ios.forEach((o) => o.disconnect()); ios = [];
  const p = PAGES[id];
  main.innerHTML = p ? p.h : INDISPO;
  document.title = p ? p.t : "Meridio";
  document.querySelectorAll(".rubnav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === fileOf(id)));
  main.querySelectorAll("form").forEach((f) => f.addEventListener("submit", (e) => e.preventDefault()));
  motion(main); main.querySelectorAll("figure[data-chart]").forEach(chart); filters(main); quiz(main); credit(main); tools(main); jeu(main); macro(main); focusArea(main); mountGlobe(main);
  const target = anchor && document.getElementById(anchor);
  anchor = null;
  if (target) target.scrollIntoView(); else scrollTo(0, 0);
  optout(main);
  gcTotal(main);
  if (!firstRoute && window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: location.pathname + location.hash });
  firstRoute = false;
}
// Quiz des fiches « Comprendre » et de la page « Quiz économie » (avec score).
function quiz(root) {
  root.querySelectorAll("fieldset[data-quiz]").forEach((f) => {
    const bs = [...f.querySelectorAll("button")], good = Number(f.dataset.quiz), out = f.querySelector(".qz");
    bs.forEach((b, i) => { b.onclick = () => {
      bs.forEach((x, j) => { x.disabled = true; x.classList.toggle("good", j === good); x.classList.toggle("bad", j === i && i !== good); });
      out.hidden = false;
      out.textContent = i === good ? "Bonne réponse !" : `Raté. La bonne réponse : ${bs[good].textContent}.`;
      const box = f.closest("[data-score]");
      if (!box) return;
      const n = Number(box.dataset.score), done = box.querySelectorAll(".qz:not([hidden])").length, ok = [...box.querySelectorAll(".qz:not([hidden])")].filter((x) => x.textContent.startsWith("Bonne")).length;
      if (done < n) return;
      const s = box.querySelector(".score");
      s.hidden = false;
      s.querySelector("b").textContent = `${ok} sur ${n}`;
      s.querySelector("p").textContent = ok >= n * 0.8 ? "Excellent score. À qui le tour ?" : ok >= n * 0.5 ? "Bien joué. Les fiches vous aideront pour le reste." : "Les fiches sont là pour ça : trois minutes chacune.";
      const sh = s.querySelector("[data-share]");
      sh.dataset.title = sh.dataset.text = `J'ai eu ${ok} sur ${n} au quiz économie de Meridio. Et vous ?`;
      s.scrollIntoView({ block: "center", behavior: RM ? "auto" : "smooth" });
    }; });
  });
}
// Simulateur de crédit (fiche « taux d'intérêt »).
function credit(root) {
  const r = [...root.querySelectorAll('input[type="range"]')];
  if (r.length !== 3) return;
  const box = r[0].closest(".card"), out = [...box.querySelectorAll("p.font-mono")];
  const eur = (v) => Math.round(v).toLocaleString("fr-FR") + " €";
  const pay = (c, n, t) => (t ? (c * t) / 1200 / (1 - (1 + t / 1200) ** -n) : c / n);
  const calc = () => {
    const [c, y, t] = r.map((x) => Number(x.value)), n = y * 12, m = pay(c, n, t), d = Math.round(m - pay(c, n, 1));
    [eur(c), `${y} ans`, `${t.toLocaleString("fr-FR")} %`].forEach((x, i) => { r[i].nextElementSibling.textContent = x; });
    [eur(m), eur(m * n - c), `${d > 0 ? "+" : d < 0 ? "−" : ""}${eur(Math.abs(d))}/mois`].forEach((x, i) => { out[i].textContent = x; });
  };
  r.forEach((x) => { x.oninput = calc; });
  calc();
}
// Outils : convertisseur et calculateurs (mêmes formules que scripts/outils.py). Rien n'est envoyé ni enregistré.
const CALC = {
  devise: (v, r) => { const x = (v.m / r[v.a]) * r[v.b]; return { r: `${dec(x, 2)} ${v.b}`, u: `1 ${v.a} = ${dec(r[v.b] / r[v.a], 4)} ${v.b}` }; },
  credit: (v) => { const m = mens(v.c, v.a, v.t), s = m * v.a * 12; return { m: euro(m), i: euro(s - v.c), s: euro(s) }; },
  emprunt: (v) => { const n = v.a * 12, r = v.t / 1200, c = r ? (v.m * (1 - (1 + r) ** -n)) / r : v.m * n; return { c: euro(c), i: euro(v.m * n - c), s: euro(v.m * n) }; },
  epargne: (v) => { const n = v.a * 12, r = v.t / 1200, k = (1 + r) ** n, f = v.c * k + (r ? (v.v * (k - 1)) / r : v.v * n), p = v.c + v.v * n; return { f: euro(f), p: euro(p), i: euro(f - p) }; },
  objectif: (v) => { const n = v.a * 12, r = v.t / 1200, k = (1 + r) ** n, m = Math.max(0, r ? ((v.b - v.c * k) * r) / (k - 1) : (v.b - v.c) / n); return { m: euro(m), v: euro(m * n), i: euro(m ? v.b - v.c - m * n : v.c * k - v.c) }; },
  livret: (v) => { const i = (v.s * v.t) / 100, e = (x) => dec(x, 2) + "\u00a0€"; return { i: e(i), m: e(i / 12), f: e(v.s + i) }; },
  quinzaine: (v) => { // un versement rapporte à partir du 16, ou du 1er du mois suivant
    if (v.j % 1 || v.m % 1 || v.j > new Date(2028, v.m, 0).getDate()) return {};
    const a = v.j <= 15, q = 24 - ((v.m - 1) * 2 + (a ? 1 : 2)), mois = (n) => new Date(2028, n, 1).toLocaleDateString("fr-FR", { month: "long" });
    return { i: dec((v.s * v.t * q) / 2400, 2) + "\u00a0€", d: a ? `16\u00a0${mois(v.m - 1)}` : v.m < 12 ? `1er\u00a0${mois(v.m)}` : "1er\u00a0janvier suivant", q: String(q) };
  },
  part: (v) => ({ r: fmtN((v.n * v.p) / 100) }),
  evolution: (v) => { if (!v.a) return {}; const e = ((v.b - v.a) / v.a) * 100, d = v.b - v.a, s = d > 0 ? "+" : d < 0 ? "−" : ""; return { r: `${s}${fmtN(Math.abs(e))}\u00a0%`, d: s + fmtN(Math.abs(d)) }; },
  remise: (v) => { const e = (v.x * v.p) / 100; return { r: dec(v.x - e, 2) + "\u00a0€", e: dec(e, 2) + "\u00a0€" }; },
  inflation: (v) => { const k = (1 + v.i / 100) ** v.a; return { r: euro(v.s / k), p: euro(v.s - v.s / k), n: euro(v.s * k) }; },
  salaire: (v) => { const k = (1 + v.h / 100) / (1 + v.i / 100) - 1, s = k > 0.00049 ? "+" : k < -0.00049 ? "−" : ""; return { d: `${s}${dec(Math.abs(k) * 100, 1)}\u00a0%`, m: s + euro(Math.abs(v.s * k)) }; },
};
const PLACE = { EUR: [46, 8], USD: [38, -90], GBP: [51, -1], CHF: [46, 7], JPY: [35, 138], CNY: [35, 110] }; // le globe se tourne vers la monnaie choisie
const dec = (x, n) => x.toLocaleString("fr-FR", { minimumFractionDigits: n, maximumFractionDigits: n });
const euro = (x) => dec(Math.round(x), 0) + "\u00a0€";
const mens = (c, a, t) => (t ? (c * t) / 1200 / (1 - (1 + t / 1200) ** (-a * 12)) : c / (a * 12));
function tools(root) {
  root.querySelectorAll(".calc").forEach((box) => {
    const f = [...box.querySelectorAll("[data-k]")], rates = box.dataset.rates ? JSON.parse(box.dataset.rates) : null;
    const run = () => {
      const v = {}; let ok = true;
      f.forEach((x) => { v[x.dataset.k] = x.tagName === "SELECT" ? x.value : x.valueAsNumber; if (x.tagName !== "SELECT" && (!Number.isFinite(x.valueAsNumber) || !x.checkValidity() && (x.validity.rangeUnderflow || x.validity.rangeOverflow))) ok = false; });
      const o = ok ? CALC[box.dataset.calc](v, rates) : {};
      box.querySelectorAll("[data-o]").forEach((b) => { b.textContent = o[b.dataset.o] || "…"; });
    };
    f.forEach((x) => { x.oninput = run; if (x.tagName === "SELECT") x.addEventListener("change", () => { const p = PLACE[x.value]; if (G && p) G.focus(p[0], p[1], 4.3); }); });
    const sw = box.querySelector("[data-swap]");
    if (sw) sw.onclick = () => { const [a, b] = box.querySelectorAll("select"); [a.value, b.value] = [b.value, a.value]; run(); };
  });
}
// Jeux : défi du jour (même tirage pour tous, heure de Paris) et quiz des capitales. Aucun score n'est enregistré.
function jeu(root) {
  const box = root.querySelector("[data-jeu]");
  if (!box) return;
  const { c, e } = JSON.parse(box.dataset.pool), defi = box.dataset.jeu === "defi", zones = Object.values(c);
  const jour = Math.round((Date.parse(new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Paris" })) - Date.parse("2026-12-24")) / 864e5) + 1;
  let seed = (jour * 2654435761) >>> 0;
  const rnd = defi ? () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; } : Math.random;
  const mix = (a) => { const b = [...a]; for (let i = b.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [b[i], b[j]] = [b[j], b[i]]; } return b; };
  const cap = (z, [pays, ville, la, lo]) => { const o = mix([ville, ...mix(z.filter((x) => x[1] !== ville)).slice(0, 3).map((x) => x[1])]); return { k: "Quelle est la capitale ?", q: pays, o, g: o.indexOf(ville), xy: [la, lo] }; };
  const tirage = (zs, n) => mix(zs.flatMap((z) => z.map((x) => [z, x]))).slice(0, n).map(([z, x]) => cap(z, x));
  const zone = { monde: () => zones, europe: () => zones.slice(0, 2), ue: () => zones.slice(0, 1) };
  const vue = box.querySelector(".jq"), fin = box.querySelector(".score");
  let z = "monde", qs, i, ok;
  const slot = box.querySelector(".gslot");
  const terre = (x, fini, juste) => { // le globe vole vers le pays ; la ville ne s'affiche qu'après la réponse
    if (!slot) return;
    const c = !fini ? "#4fd8eb" : juste ? "#6fd39a" : "#ff7a5c";
    const st = x.xy ? { pins: [{ lat: x.xy[0], lon: x.xy[1], c, lead: true, title: x.q, k: "" }], labels: [{ lat: x.xy[0], lon: x.xy[1], html: `<span>${esc(fini ? x.o[x.g] : x.q)}</span>` }], focus: [x.xy[0], x.xy[1], 4.3], jour: x.xy[1] } : { focus: [30, 10, 4.3], jour: 10 };
    slot.dataset.state = JSON.stringify(st);
    if (G) G.set(st);
  };
  const start = () => {
    qs = defi ? [...tirage(zones, 4), ((x) => ({ k: "Économie", q: x[0], o: x[1], g: x[2] }))(e[((jour % e.length) + e.length) % e.length])] : tirage(zone[z](), 10);
    i = 0; ok = []; fin.hidden = true; vue.hidden = false; montre(false);
  };
  const montre = (focus) => {
    const x = qs[i];
    terre(x);
    vue.innerHTML = `<p class="jp"><span>${esc(x.k)}</span><span>${i + 1} / ${qs.length}</span></p><h2>${esc(x.q)}</h2><div class="qo">${x.o.map((o) => `<button type="button">${esc(o)}</button>`).join("")}</div><p class="qz" aria-live="polite"></p><button class="btn kofi" type="button" data-suite hidden>${i + 1 < qs.length ? "Question suivante" : "Voir mon score"}</button>`;
    const bs = [...vue.querySelectorAll(".qo button")], suite = vue.querySelector("[data-suite]");
    bs.forEach((b, j) => { b.onclick = () => {
      ok.push(j === x.g);
      terre(x, true, j === x.g);
      bs.forEach((y, k) => { y.disabled = true; y.classList.toggle("good", k === x.g); y.classList.toggle("bad", k === j && j !== x.g); });
      vue.querySelector(".qz").textContent = j === x.g ? "Bonne réponse !" : `Raté. La bonne réponse : ${x.o[x.g]}.`;
      suite.hidden = false; suite.focus({ preventScroll: true });
    }; });
    suite.onclick = () => { if (++i < qs.length) montre(true); else bilan(); };
    if (focus) vue.focus({ preventScroll: true });
  };
  const bilan = () => {
    const n = ok.filter(Boolean).length, gr = ok.map((x) => (x ? "🟩" : "🟥")).join(""), [g, t] = fin.querySelectorAll("p");
    vue.hidden = true; fin.hidden = false;
    fin.querySelector("b").textContent = `${n} sur ${ok.length}`;
    g.textContent = gr;
    t.textContent = defi ? "Prochain défi demain. Et vos proches, ils font combien ?" : n === ok.length ? "Sans faute. Bravo !" : "Une autre partie ? Les questions changent.";
    fin.querySelector("[data-share]").dataset.text = defi ? `Défi Meridio n°${jour} : ${n}/${ok.length}\n${gr}\nEt vous ?` : `${n}/${ok.length} au quiz des capitales (${{ monde: "monde", europe: "Europe", ue: "Union européenne" }[z]})\n${gr}\nEt vous ?`;
    fin.scrollIntoView({ block: "nearest" });
  };
  const re = box.querySelector("[data-rejouer]");
  if (re) re.onclick = start;
  box.querySelectorAll("[data-zone]").forEach((b) => { b.onclick = () => { z = b.dataset.zone; box.querySelectorAll("[data-zone]").forEach((y) => y.setAttribute("aria-pressed", String(y === b))); start(); }; });
  start();
}
// Partage : menu du téléphone ou de la tablette, sinon copie du lien. Aucun traceur.
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-share]");
  if (!b) return;
  try {
    if (navigator.share) await navigator.share({ title: b.dataset.title, text: b.dataset.text || "", url: b.dataset.share });
    else { await navigator.clipboard.writeText((b.dataset.text ? b.dataset.text + " " : "") + b.dataset.share); const t = b.textContent; b.textContent = "Lien copié"; setTimeout(() => { b.textContent = t; }, 2000); }
  } catch (err) { /* partage annulé */ }
});
// Compteur public (réglage GoatCounter « Allow adding visitor counts on your website »).
function gcTotal(root) {
  const box = root.querySelector("[data-gc]"), out = root.querySelector("#gc-total");
  if (!box || !out || !/^[a-z0-9-]+$/.test(box.dataset.gc)) return;
  fetch(`https://${box.dataset.gc}.goatcounter.com/counter/TOTAL.json`).then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((d) => { out.textContent = String(d.count).replace(/[,\u202f]/g, " "); })
    .catch(() => { out.parentElement.hidden = true; });
}
// Refus de la mesure d'audience (GoatCounter respecte la clé "skipgc").
function optout(root) {
  const b = root.querySelector("#gc-optout");
  if (!b) return;
  const st = root.querySelector("#gc-state");
  const paint = () => { const off = localStorage.getItem("skipgc") === "t"; st.textContent = off ? "Mesure d'audience désactivée sur cet appareil." : "Mesure d'audience active (anonyme, sans cookie)."; b.textContent = off ? "Réactiver la mesure" : "Refuser la mesure d'audience"; };
  b.onclick = () => { if (localStorage.getItem("skipgc") === "t") localStorage.removeItem("skipgc"); else localStorage.setItem("skipgc", "t"); paint(); };
  paint();
}
addEventListener("popstate", nav);
addEventListener("hashchange", nav);
fetch("pages.json").then((r) => r.json()).then((p) => { PAGES = p; route(); }).catch(() => { main.innerHTML = INDISPO; });
}
