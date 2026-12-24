// Meridio · globe 3D réaliste (imagerie NASA Blue Marble et Black Marble).
// Un seul moteur pour l'accueil, les rubriques et les rendus fixes.
import * as T from "three";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
const D2R = Math.PI / 180;

// Même convention que la SphereGeometry de three.js : longitude 0 sur +X, est vers −Z.
export function ll(lat, lon, r = 1) {
  const a = lat * D2R, b = lon * D2R, c = Math.cos(a) * r;
  return new T.Vector3(c * Math.cos(b), Math.sin(a) * r, -c * Math.sin(b));
}

// Point subsolaire approximatif (précision de l'ordre du degré), pour un terminateur jour/nuit réel.
export function subsolar(date = new Date()) {
  const start = Date.UTC(date.getUTCFullYear(), 0, 0);
  const n = (date - start) / 864e5;
  const decl = -23.44 * Math.cos((2 * Math.PI / 365) * (n + 10));
  const h = date.getUTCHours() + date.getUTCMinutes() / 60;
  return { lat: decl, lon: -15 * (h - 12) };
}

const VS = `varying vec2 vUv;varying vec3 vN;varying vec3 vW;
void main(){vUv=uv;vN=normalize(mat3(modelMatrix)*normal);vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`;
const FS = `uniform sampler2D dayT;uniform sampler2D nightT;uniform vec3 sun;uniform float lightsK;uniform float ambient;uniform float ready;
varying vec2 vUv;varying vec3 vN;varying vec3 vW;
void main(){
 vec3 N=normalize(vN);vec3 V=normalize(cameraPosition-vW);float l=dot(N,sun);
 vec3 d=mix(vec3(.04,.09,.2),texture2D(dayT,vUv).rgb,ready);vec3 n=texture2D(nightT,vUv).rgb*ready;
 float dayF=smoothstep(-.16,.2,l);
 vec3 lit=d*(ambient+1.12*max(l,0.));
 float lum=max(max(n.r,n.g),n.b);
 vec3 lights=vec3(1.,.82,.55)*smoothstep(.2,.62,lum)*lightsK+n*vec3(.2,.26,.4);
 float w=smoothstep(.02,.14,d.b-d.r)*smoothstep(.42,.2,d.g);
 vec3 H=normalize(sun+V);float sp=pow(max(dot(N,H),0.),64.)*w*.32*dayF;
 vec3 col=mix(lights+d*.04,lit,dayF)+vec3(.9,.95,1.)*sp;
 float fr=pow(1.-max(dot(N,V),0.),2.6);
 col+=vec3(.22,.5,1.)*fr*(.12+.8*smoothstep(-.3,.6,l));
 gl_FragColor=vec4(col,1.);}`;
const AVS = `varying vec3 vN;varying vec3 vV;void main(){vN=normalize(normalMatrix*normal);vV=normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
const AFS = `uniform vec3 sun;uniform float k;varying vec3 vN;varying vec3 vV;
void main(){float i=pow(max(0.,.7-dot(vN,vec3(0.,0.,1.))),3.2);float s=smoothstep(-.45,.5,dot(normalize(vV),sun));
 vec3 c=mix(vec3(.12,.22,.55),vec3(.33,.66,1.),s);gl_FragColor=vec4(c*i*k*(.35+.9*s),1.);}`;
const ARC_FS = `uniform float t;uniform float o;uniform vec3 c;uniform float a;varying float vU;
void main(){float h=fract(t*.2+o)*1.4-.2;float d=vU-h;float tr=smoothstep(-.28,0.,d)*(1.-smoothstep(0.,.02,d));gl_FragColor=vec4(mix(c,vec3(1.),tr*.6),(.55+tr*.45)*a);}`;
const ARC_VS = `varying float vU;void main(){vU=uv.x;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;

export function createGlobe(opts = {}) {
  const mobile = opts.mobile ?? innerWidth < 820;
  const canvas = document.createElement("canvas");
  canvas.className = "gl-canvas";
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: !!opts.still });
  renderer.setPixelRatio(opts.dpr ?? Math.min(devicePixelRatio || 1, mobile ? 1.3 : 1.75));
  renderer.setClearColor(0, 0);
  const scene = new T.Scene();
  const cam = new T.PerspectiveCamera(30, 1, 0.05, 100);
  let dist = opts.dist ?? 4.2, distT = dist;
  cam.position.set(0, 0, dist);

  const dotTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d"); const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "#fff"); gr.addColorStop(.35, "rgba(255,255,255,.8)"); gr.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return new T.CanvasTexture(c); })();

  // Terre
  const earth = new T.Group(); scene.add(earth);
  const uni = { dayT: { value: null }, nightT: { value: null }, sun: { value: new T.Vector3(1, 0, 0) }, lightsK: { value: opts.lightsK ?? 1.5 }, ambient: { value: opts.ambient ?? .06 }, ready: { value: 0 } };
  const blank = new T.DataTexture(new Uint8Array([10, 20, 50, 255]), 1, 1); blank.needsUpdate = true; uni.dayT.value = blank; uni.nightT.value = blank;
  const earthMesh = new T.Mesh(new T.SphereGeometry(1, mobile ? 96 : 160, mobile ? 48 : 80), new T.ShaderMaterial({ uniforms: uni, vertexShader: VS, fragmentShader: FS }));
  earth.add(earthMesh);
  const loader = new T.TextureLoader();
  const load = (u, again = 2) => new Promise((ok) => loader.load(u, (t) => { t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); ok(t); }, undefined, () => (again ? setTimeout(() => load(u, again - 1).then(ok), 1500) : ok(null))));
  const ready = Promise.all([load(opts.day), load(opts.night)]).then(([d, n]) => { if (d) uni.dayT.value = d; if (n) uni.nightT.value = n; uni.ready.value = d ? 1 : 0; requestRender(); return !!d; });

  // Atmosphère
  const atmoU = { sun: uni.sun, k: { value: 1.1 } };
  const atmo = new T.Mesh(new T.SphereGeometry(1.085, 64, 48), new T.ShaderMaterial({ uniforms: { sun: { value: new T.Vector3() }, k: atmoU.k }, vertexShader: AVS, fragmentShader: AFS, side: T.BackSide, blending: T.AdditiveBlending, transparent: true, depthWrite: false }));
  scene.add(atmo);

  // Méridiens et parallèles
  const gr = [];
  for (let lo = -180; lo < 180; lo += 30) for (let la = -80; la < 80; la += 4) gr.push(ll(la, lo, 1.004), ll(la + 4, lo, 1.004));
  for (let la = -60; la <= 60; la += 30) for (let lo = -180; lo < 180; lo += 4) gr.push(ll(la, lo, 1.004), ll(la, lo + 4, 1.004));
  const grat = new T.LineSegments(new T.BufferGeometry().setFromPoints(gr), new T.LineBasicMaterial({ color: 0x7fb4ff, transparent: true, opacity: .07, depthWrite: false }));
  earth.add(grat);

  // Frontières
  if (opts.geo && opts.geo.b) {
    const bp = [];
    opts.geo.b.forEach((l) => { for (let i = 0; i < l.length - 2; i += 2) bp.push(ll(l[i + 1], l[i], 1.0025), ll(l[i + 3], l[i + 2], 1.0025)); });
    earth.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(bp), new T.LineBasicMaterial({ color: 0xbfd6ff, transparent: true, opacity: opts.borders ?? .16, depthWrite: false })));
  }

  // Étoiles
  const sp = []; for (let i = 0; i < (mobile ? 400 : 1100); i++) { const v = new T.Vector3().randomDirection().multiplyScalar(30 + Math.random() * 20); sp.push(v.x, v.y, v.z); }
  const sg = new T.BufferGeometry(); sg.setAttribute("position", new T.Float32BufferAttribute(sp, 3));
  scene.add(new T.Points(sg, new T.PointsMaterial({ size: .12, map: dotTex, color: 0x8fb0e8, transparent: true, opacity: .5, depthWrite: false })));

  // Calques éditoriaux
  const layer = new T.Group(); earth.add(layer);
  const arcMats = []; const labels = []; const hits = []; let pulses = [];
  const overlay = document.createElement("div"); overlay.className = "gl-labels";
  const tip = document.createElement("div"); tip.className = "gl-tip"; tip.setAttribute("role", "status"); overlay.appendChild(tip);
  const col = (c) => new T.Color(c);

  function clearLayer() {
    while (layer.children.length) { const o = layer.children.pop(); o.traverse((x) => { x.geometry && x.geometry.dispose(); }); }
    arcMats.length = 0; hits.length = 0; pulses = [];
    labels.forEach((l) => l.el.remove()); labels.length = 0;
  }
  function addLabel(lat, lon, html, cls = "", r = 1.02) { const el = document.createElement("div"); el.className = "gl-lab " + cls; el.innerHTML = html; overlay.appendChild(el); labels.push({ p: ll(lat, lon, r), el }); return el; }
  function addPin(p) {
    const c = col(p.c || "#4fd8eb");
    const core = new T.Mesh(new T.SphereGeometry((p.lead ? .016 : .011) * (opts.pinScale ?? 1), 12, 12), new T.MeshBasicMaterial({ color: c }));
    core.position.copy(ll(p.lat, p.lon, 1.006)); layer.add(core);
    const halo = new T.Sprite(new T.SpriteMaterial({ map: dotTex, color: c, transparent: true, blending: T.AdditiveBlending, depthWrite: false }));
    halo.position.copy(ll(p.lat, p.lon, 1.012)); const ps = opts.pinScale ?? 1; halo.scale.setScalar((p.lead ? .085 : .06) * ps); layer.add(halo); pulses.push({ s: halo, b: (p.lead ? .085 : .06) * ps, o: Math.random() });
    const hb = new T.Mesh(new T.SphereGeometry(.045, 8, 8), new T.MeshBasicMaterial({ visible: false })); hb.position.copy(core.position); hb.userData = p; layer.add(hb); hits.push(hb);
  }
  function addArc(a, b, c, k = 1, off = 0) {
    const A = ll(a[0], a[1], 1.004), B = ll(b[0], b[1], 1.004);
    const M = A.clone().add(B).normalize().multiplyScalar(1 + .08 + A.distanceTo(B) * .2 * k);
    const g = new T.TubeGeometry(new T.QuadraticBezierCurve3(A, M, B), 72, opts.arcW ?? .0032, 6, false);
    const m = new T.ShaderMaterial({ uniforms: { t: { value: 0 }, o: { value: off }, c: { value: col(c) }, a: { value: 1 } }, vertexShader: ARC_VS, fragmentShader: ARC_FS, transparent: true, depthWrite: false, blending: T.AdditiveBlending });
    arcMats.push(m); layer.add(new T.Mesh(g, m)); return M;
  }
  function addCountry(iso, c) {
    const rings = opts.geo && opts.geo.c && opts.geo.c[iso]; if (!rings) return;
    const pts = []; rings.forEach((r) => { for (let i = 0; i < r.length - 2; i += 2) pts.push(ll(r[i + 1], r[i], 1.004), ll(r[i + 3], r[i + 2], 1.004)); });
    layer.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(pts), new T.LineBasicMaterial({ color: col(c), transparent: true, opacity: .95, depthWrite: false })));
  }
  function addColumn(lat, lon, h, c, lab) {
    const n = ll(lat, lon, 1).normalize();
    const m = new T.Mesh(new T.CylinderGeometry(.013, .013, 1, 20, 1, true), new T.MeshBasicMaterial({ color: col(c), transparent: true, opacity: .78, side: T.DoubleSide, depthWrite: false, blending: T.AdditiveBlending }));
    m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), n); m.userData.h = h; m.userData.n = n; m.scale.y = .001; m.position.copy(n.clone().multiplyScalar(1.0005));
    layer.add(m);
    const cap = new T.Sprite(new T.SpriteMaterial({ map: dotTex, color: col(c), transparent: true, blending: T.AdditiveBlending, depthWrite: false })); cap.scale.setScalar(.06); layer.add(cap); m.userData.cap = cap;
    grow.push(m);
    if (lab) { const el = addLabel(lat, lon, lab, "col"); m.userData.lab = labels[labels.length - 1]; }
  }
  const grow = [];

  // État et interaction
  const rot = { x: 0, y: 0 }, tgt = { x: 0, y: 0 }, vel = { x: 0, y: 0 };
  let slot = null, visible = false, running = false, dirty = true, idle = 0, hover = null, t = 0;
  function faceAngles(lat, lon) { return { x: lat * D2R * .9, y: -Math.PI / 2 - lon * D2R }; }
  function focus(lat, lon, d) { const a = faceAngles(lat, lon); tgt.x = a.x; let y = a.y; while (y - rot.y > Math.PI) y -= 2 * Math.PI; while (rot.y - y > Math.PI) y += 2 * Math.PI; tgt.y = y; if (d) distT = d; idle = 0; if (RM || opts.still) { rot.x = tgt.x; rot.y = tgt.y; dist = distT; } requestRender(); }
  const ray = new T.Raycaster(), mv = new T.Vector2();
  let down = null;
  canvas.style.touchAction = "pan-y";
  const LIM = 1.1;
  // au-delà de la butée d'inclinaison, le globe résiste au lieu de s'arrêter net
  const tilt = (x, dx) => { const over = Math.abs(x) > LIM; return x + (over && Math.sign(dx) === Math.sign(x) ? dx * .25 : dx); };
  canvas.addEventListener("pointerdown", (e) => {
    if (down) return; // un seul doigt pilote le globe : un second contact ne le fait pas sauter
    down = { x: e.clientX, y: e.clientY, rx: rot.y, moved: 0, id: e.pointerId, t: performance.now() }; vel.x = vel.y = 0; idle = 0;
    try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
  });
  const release = (e) => { if (!down || e.pointerId !== down.id) return; const click = down.moved < 6; down = null; if (click && hover && opts.onPick) opts.onPick(hover.userData); requestRender(); };
  addEventListener("pointerup", release);
  addEventListener("pointercancel", release);
  addEventListener("pointermove", (e) => {
    if (down) { if (e.pointerId !== down.id) return; const now = performance.now(), ms = Math.max(8, now - down.t); down.t = now;
      const dx = e.clientX - down.x, dy = e.clientY - down.y; down.moved = Math.max(down.moved, Math.abs(dx) + Math.abs(dy)); down.x = e.clientX; down.y = e.clientY;
      if (e.pointerType === "touch" && Math.abs(dy) > Math.abs(dx)) return;
      const ry = dx * .0055, rx = dy * .004;
      vel.y = ry * (16.7 / ms); vel.x = rx * (16.7 / ms); // vitesse réelle du geste, en radians par image de 60 Hz
      tgt.y += ry; tgt.x = tilt(tgt.x, rx); idle = 0; requestRender(); return; }
    if (!slot) return; const r = canvas.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) { setHover(null); return; }
    mv.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(mv, cam);
    const hit = ray.intersectObjects([earthMesh, ...hits])[0]; setHover(hit && hit.object !== earthMesh ? hit.object : null);
  }, { passive: true });
  function setHover(o) { if (o === hover) return; hover = o; canvas.style.cursor = o ? "pointer" : "grab";
    if (o) { tip.innerHTML = `<div class="gtip"><b style="color:${o.userData.c}">${esc(o.userData.k || "")}</b>${esc(o.userData.title)}${o.userData.id ? `<span class="gk">Cliquer pour lire</span>` : ""}</div>`; tip.classList.add("on"); } else tip.classList.remove("on"); requestRender(); }

  function requestRender() { dirty = true; if (!running && slot) frame(); }
  const sunLocal = new T.Vector3(), sunT = new T.Vector3(); let jour = null; // jour : longitude à éclairer (jeux, en-têtes) ; sinon, le vrai soleil
  function updateSun() { const s = jour == null ? subsolar(opts.date || new Date()) : { lat: 18, lon: jour - 25 }; sunT.copy(ll(s.lat, s.lon)).normalize(); }
  updateSun(); sunLocal.copy(sunT); setInterval(updateSun, 60000);
  const v3 = new T.Vector3(), camDir = new T.Vector3();
  function project() {
    if (!slot) return; const w = slot.clientWidth, h = slot.clientHeight; camDir.copy(cam.position).normalize();
    labels.forEach((l) => { v3.copy(l.p).applyQuaternion(earth.quaternion); const vis = v3.clone().normalize().dot(camDir) > .18; v3.project(cam);
      l.el.style.transform = `translate(${((v3.x + 1) / 2 * w).toFixed(1)}px,${((1 - v3.y) / 2 * h).toFixed(1)}px)`; l.el.style.opacity = vis ? 1 : 0; });
    if (hover) { v3.copy(hover.position).applyQuaternion(earth.quaternion).project(cam); tip.style.transform = `translate(${((v3.x + 1) / 2 * w).toFixed(1)}px,${((1 - v3.y) / 2 * h).toFixed(1)}px)`; }
  }
  const clock = new T.Clock();
  function frame() {
    const dt = Math.min(.05, clock.getDelta()); t += dt; idle += dt;
    if (!down) {
      const f = dt * 60, decay = Math.pow(.92, f); // élan identique à 60 Hz comme à 120 Hz
      tgt.y += vel.y * f; tgt.x += vel.x * f; vel.x *= decay; vel.y *= decay;
      if (Math.abs(tgt.x) > LIM) { tgt.x += (Math.sign(tgt.x) * LIM - tgt.x) * (1 - Math.pow(.001, dt)); vel.x *= .5; } // retour élastique à la butée
      if (Math.abs(vel.x) + Math.abs(vel.y) < 1e-5) vel.x = vel.y = 0;
    }
    if (!RM && idle > 5 && !hover && !down && opts.autorotate !== false) tgt.y += dt * .03 * Math.min(1, (idle - 5) / 2.5); // la rotation reprend progressivement
    const k = RM ? 1 : 1 - Math.pow(.015, dt);
    rot.x += (tgt.x - rot.x) * k; rot.y += (tgt.y - rot.y) * k; dist += (distT - dist) * k;
    earth.rotation.set(rot.x, rot.y, 0); cam.position.set(0, 0, dist);
    if (opts.still || RM) sunLocal.copy(sunT); else { sunLocal.lerp(sunT, k); if (sunLocal.lengthSq() < .01) sunLocal.copy(sunT); sunLocal.normalize(); }
    uni.sun.value.copy(sunLocal).applyQuaternion(earth.quaternion); atmo.material.uniforms.sun.value.copy(uni.sun.value);
    arcMats.forEach((m) => (m.uniforms.t.value = RM ? .5 : t));
    pulses.forEach((p) => { const f = RM ? .5 : (t * .7 + p.o) % 1; p.s.scale.setScalar(p.b * (1 + f * 1.1)); p.s.material.opacity = 1 - f * .8; });
    grow.forEach((m) => { const h = m.userData.h; m.scale.y += (h - m.scale.y) * (RM ? 1 : .08); m.position.copy(m.userData.n).multiplyScalar(1 + m.scale.y / 2); m.userData.cap.position.copy(m.userData.n).multiplyScalar(1 + m.scale.y + .005); if (m.userData.lab) m.userData.lab.p.copy(m.userData.n).multiplyScalar(1 + m.scale.y + .06); });
    renderer.render(scene, cam); project(); dirty = false;
  }
  function loop() { const want = !!slot && visible && !document.hidden && !opts.still; if (want && !running) { running = true; clock.getDelta(); renderer.setAnimationLoop(frame); } else if (!want && running) { running = false; renderer.setAnimationLoop(null); } }
  document.addEventListener("visibilitychange", loop);
  const io = new IntersectionObserver((e) => { visible = e[0].isIntersecting; loop(); });
  const ro = new ResizeObserver(() => size());
  function size() { if (!slot) return; const w = slot.clientWidth, h = slot.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); cam.aspect = w / h; cam.fov = w / h < 1 ? 30 / Math.max(.62, w / h) : 30; cam.updateProjectionMatrix(); frame(); }

  // La tablette ou le téléphone peut couper la 3D pour économiser la mémoire : l'image fixe prend le relais, puis le globe revient.
  let lost = 0;
  canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); if (slot) slot.classList.remove("live"); canvas.classList.remove("on"); lost = setTimeout(() => opts.onLost && opts.onLost(), 2500); });
  canvas.addEventListener("webglcontextrestored", () => { clearTimeout(lost); if (slot) slot.classList.add("live"); canvas.classList.add("on"); size(); requestRender(); });

  const api = {
    canvas, ready, focus,
    attach(s) { if (slot) api.detach(); slot = s; s.appendChild(canvas); s.appendChild(overlay); io.observe(s); ro.observe(s); size(); ready.then((ok) => { if (ok && slot === s) { canvas.classList.add("on"); s.classList.add("live"); } }); loop(); },
    detach() { if (!slot) return; io.unobserve(slot); ro.unobserve(slot); slot = null; visible = false; setHover(null); loop(); },
    set(state = {}) {
      clearLayer(); grow.length = 0; jour = state.jour ?? null; updateSun();
      (state.countries || []).forEach((c) => addCountry(c.iso, c.c));
      (state.pins || []).forEach(addPin);
      (state.arcs || []).forEach((a, i) => { const M = addArc(a.a, a.b, a.c, a.k || 1, i * .17 % 1); if (a.label) { const mid = M.clone().normalize(); const lat = Math.asin(mid.y) / D2R, lon = -Math.atan2(mid.z, mid.x) / D2R; addLabel(lat, lon, a.label, "arc", M.length() * .98); } });
      (state.columns || []).forEach((c) => addColumn(c.lat, c.lon, c.h, c.c, c.label));
      (state.labels || []).forEach((l) => addLabel(l.lat, l.lon, l.html, l.cls || ""));
      if (state.focus) focus(state.focus[0], state.focus[1], state.focus[2]);
      overlay.appendChild(tip); requestRender();
    },
    render() { frame(); },
    setDate(d) { opts.date = d; updateSun(); requestRender(); },
    snap(lat, lon, d) { rot.x = tgt.x = faceAngles(lat, lon).x; rot.y = tgt.y = faceAngles(lat, lon).y; dist = distT = d || dist; frame(); },
    dispose() { clearTimeout(lost); api.detach(); renderer.setAnimationLoop(null); canvas.remove(); overlay.remove(); renderer.dispose(); },
    renderer, scene, cam, earth
  };
  return api;
}
