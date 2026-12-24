"""Tableau de bord de Meridio : métriques du fil, santé des flux, trafic (GoatCounter) et pistes d'amélioration.

Produit :
  data/metrics-latest.json   instantané du jour (lu par l'agent quotidien)
  data/metrics-history.json  une ligne par jour, 180 jours
  dist/tableau-de-bord.html  page visuelle, non indexée
  dist/metrics.json          même contenu que metrics-latest, en ligne
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")

ACCENT = "#b69cff"      # série unique : violet néon
ACCENT_DEEP = "#7c3aed"
SURFACE = "rgba(28,14,58,.62)"
INK, SOFT, MUTE, GRID = "#f3eeff", "#d3c6f5", "#9d8fc4", "rgba(182,156,255,.16)"
GOOD, WARN, BAD = "#6fd39a", "#f2c14e", "#ff7a5c"


def esc(s) -> str:
    return escape(str(s), quote=True)


def fmt(n) -> str:
    return "—" if n is None else f"{n:,}".replace(",", "\u202f")


# ---------- GoatCounter ----------
def last_total() -> dict | None:
    try:
        t = json.loads((Path(__file__).resolve().parent.parent / "data" / "metrics-latest.json").read_text(encoding="utf-8"))["traffic"]
        return t if t.get("total_30d") and t.get("daily") else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def goatcounter(code: str, token: str, today: dt.date) -> dict | None:
    if not (code and token):
        return None
    start = (today - dt.timedelta(days=30)).isoformat()

    def api(path, **q):
        q = {"start": start, **q}  # fin par défaut : maintenant
        req = urllib.request.Request(f"https://{code}.goatcounter.com/api/v0/{path}?{urllib.parse.urlencode(q)}",
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                                              "User-Agent": "meridio-dashboard"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {e.code} sur {path} : {body}") from None

    out = {"daily": {}, "pages": [], "refs": []}
    err = None
    for wait in (0, 3, 8):  # GoatCounter répond parfois « introuvable » alors que le compte existe
        time.sleep(wait)
        try:
            tot = api("stats/total")
            err = None
            break
        except Exception as e:
            err = e
    if err is None:
        for s in tot.get("stats", []):
            out["daily"][s.get("day", "")[:10]] = int(s.get("daily", 0))
        out["total_30d"] = max(0, int(tot.get("total", 0)) - int(tot.get("total_events", 0)))  # sans les clics
    else:
        print(f"  ! GoatCounter total : {err}"[:400], file=sys.stderr)
        old = last_total()
        if old:  # dernier relevé connu plutôt qu'un faux zéro
            out["daily"], out["total_30d"], out["stale"] = old["daily"], old["total_30d"], True
        elif "HTTP 404" in str(err):
            out["total_30d"] = 0  # compte branché, aucune visite enregistrée pour l'instant
        else:
            return None
    try:
        hits = [{"path": h.get("path", ""), "title": h.get("title", ""), "count": int(h.get("count", 0)), "event": bool(h.get("event"))}
                for h in api("stats/hits", limit=100).get("hits", [])]
        merged = {}  # anciennes adresses « /#page » et nouvelles « /page.html » comptées ensemble
        for h in hits:
            if not h["event"]:
                path = "/" if h["path"] in ("/#une", "/index.html") else h["path"].replace("/#", "/") + ".html" if h["path"].startswith("/#") else h["path"].split("#")[0] or "/"
                m = merged.setdefault(path, {**h, "path": path, "count": 0})
                m["count"] += h["count"]
        out["pages"] = sorted(merged.values(), key=lambda h: -h["count"])[:10]
        out["partages"] = sum(h["count"] for h in hits if h["path"].strip("/") == "clic-partage")
        out["soutenir_views"] = sum(h["count"] for h in hits if "soutenir" in h["path"] and not h["event"])
        out["kofi_clicks"] = sum(h["count"] for h in hits if h["path"].strip("/") == "clic-kofi")
    except Exception as e:
        print(f"  ! GoatCounter pages : {e}"[:200], file=sys.stderr)
    try:
        out["refs"] = [{"name": r.get("name") or "(direct)", "count": int(r.get("count", 0))}
                       for r in api("stats/toprefs", limit=50).get("stats", [])]
        out["bluesky_30d"] = sum(r["count"] for r in out["refs"] if is_bluesky(r["name"]))
    except Exception as e:
        print(f"  ! GoatCounter provenances : {e}"[:200], file=sys.stderr)
    try:  # chaque lien de post porte utm_campaign=AAAA-MM-JJ : visites exactes par post
        out["bluesky_by_day"] = {r["name"]: int(r.get("count", 0)) for r in api("stats/campaigns", limit=100).get("stats", [])
                                 if len(r.get("name", "")) == 10 and r["name"][:2] == "20"}
    except Exception as e:
        print(f"  ! GoatCounter campagnes : {e}"[:200], file=sys.stderr)
    return out


def is_bluesky(name: str) -> bool:
    n = (name or "").lower()
    return "bluesky" in n or "bsky" in n


# ---------- pistes d'amélioration (règles simples, lues aussi par l'agent) ----------
def advice(cfg: dict, snap: dict) -> list[dict]:
    a = []
    sup = cfg.get("support", {})
    if not cfg.get("goatcounter_code"):
        a.append({"p": 1, "k": "mesure", "t": "Activer la mesure d'audience GoatCounter (étape 4 du guide) : sans chiffres, impossible d'optimiser."})
    elif snap.get("traffic") is None:
        a.append({"p": 2, "k": "mesure", "t": "Ajouter le secret GOATCOUNTER_TOKEN dans GitHub pour que le tableau de bord lise le trafic."})
    if not cfg.get("google_site_verification"):
        a.append({"p": 1, "k": "seo", "t": "Valider le site dans Google Search Console et envoyer sitemap.xml (étape 5 du guide)."})
    if not (sup.get("kofi") or sup.get("liberapay")):
        a.append({"p": 1, "k": "revenus", "t": "Créer une page Ko-fi ou Liberapay : les boutons « Soutenir » restent cachés tant qu'aucun lien n'est renseigné."})
    if sup.get("kofi") and not cfg.get("editor", {}).get("name"):
        a.append({"p": 2, "k": "légal", "t": "Compléter l'identité de l'éditeur (nom, adresse) dans config.json : obligatoire dès le premier don reçu sur Ko-fi."})
    if cfg.get("agent_actif") is False:
        a.append({"p": 1, "k": "agent", "t": "L'agent est en pause (agent_actif = false) : plus aucun post ni amélioration automatique."})
    st = snap.get("bluesky_status", {})
    for part, lab in (("post", "Le dernier post Bluesky"), ("profil", "La mise à jour du profil Bluesky"), ("stats", "La lecture des statistiques Bluesky")):
        if st.get(part) and not st[part].get("ok"):
            a.append({"p": 1 if part == "post" else 2, "k": "bluesky", "t": f"{lab} a échoué : {st[part].get('error', 'erreur inconnue')[:140]}"})
    down = [f["name"] for f in snap["feeds"] if not f["ok"]]
    if down:
        a.append({"p": 2, "k": "contenu", "t": f"Flux en panne : {', '.join(down)}. Vérifier l'adresse ou le remplacer."})
    empty = [r["label"] for r in snap["rubrics"] if r["n"] == 0]
    if empty:
        a.append({"p": 3, "k": "contenu", "t": f"Rubriques vides dans le fil : {', '.join(empty)}. Ajouter une source ou des mots-clés."})
    t = snap.get("traffic") or {}
    if t and t.get("total_30d", 0) < 300:
        a.append({"p": 2, "k": "audience", "t": "Moins de 300 visites en 30 jours : partager le fil sur les réseaux (X, LinkedIn, Reddit r/france) et soigner les titres des pages."})
    refs = {r["name"].lower(): r["count"] for r in t.get("refs", [])}
    if t and not any("google" in k for k in refs):
        a.append({"p": 3, "k": "seo", "t": "Aucune visite venant de Google pour l'instant : c'est normal les premières semaines, vérifier l'indexation dans Search Console."})
    return sorted(a, key=lambda x: x["p"])


# ---------- graphiques SVG (sans JavaScript, infobulles natives) ----------
def hbars(rows: list[tuple[str, int]], unit: str) -> str:
    if not rows:
        return '<p class="na">Pas encore de données.</p>'
    mx = max(n for _, n in rows) or 1
    lw, bw, rh = 150, 230, 26
    h = rh * len(rows)
    out = [f'<svg viewBox="0 0 {lw + bw + 60} {h}" role="img" aria-label="Diagramme en barres" class="chart">']
    for i, (lab, n) in enumerate(rows):
        y = i * rh
        w = max(2, bw * n / mx) if n else 0
        out.append(f'<g><title>{esc(lab)} : {fmt(n)} {unit}</title>'
                   f'<rect x="0" y="{y}" width="{lw + bw + 60}" height="{rh}" fill="transparent"/>'
                   f'<text x="{lw - 10}" y="{y + 17}" text-anchor="end" class="lab">{esc(lab)}</text>'
                   + (f'<rect x="{lw}" y="{y + 6}" width="{w:.1f}" height="14" rx="4" fill="url(#vg-h)" class="bar"/>' if n else "")
                   + f'<text x="{lw + w + 8:.1f}" y="{y + 17}" class="val">{fmt(n)}</text></g>')
    out.append("</svg>")
    return "".join(out)


def columns(series: list[tuple[str, int | None]], unit: str) -> str:
    vals = [v for _, v in series if v is not None]
    if not vals:
        return '<p class="na">Pas encore de données : elles s\'accumulent jour après jour.</p>'
    mx = max(vals) or 1
    W, H, pad_l, pad_b, pad_t = 640, 200, 40, 24, 14
    n = len(series)
    step = (W - pad_l - 6) / n
    bw = max(3, min(18, step - 2))
    out = [f'<svg viewBox="0 {-pad_t} {W} {H + pad_b + pad_t}" role="img" aria-label="Évolution par jour" class="chart">']
    for frac in (0.5, 1):
        y = H - H * frac
        out.append(f'<line x1="{pad_l}" x2="{W}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}"/>'
                   f'<text x="{pad_l - 6}" y="{y + 4:.1f}" text-anchor="end" class="ax">{fmt(round(mx * frac))}</text>')
    out.append(f'<line x1="{pad_l}" x2="{W}" y1="{H}" y2="{H}" stroke="{MUTE}"/>')
    for i, (day, v) in enumerate(series):
        x = pad_l + i * step + (step - bw) / 2
        label = dt.date.fromisoformat(day).strftime("%d/%m")
        if v is not None:
            bh = max(2, H * v / mx) if v else 0
            out.append(f'<g><title>{label} : {fmt(v)} {unit}</title><rect x="{pad_l + i * step:.1f}" y="0" width="{step:.1f}" height="{H}" fill="transparent"/>'
                       + (f'<rect x="{x:.1f}" y="{H - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="url(#vg-v)" class="bar"/>' if v else "") + "</g>")
        if i in (0, n - 1) or (n > 10 and i == n // 2):
            anchor = "start" if i == 0 else "end" if i == n - 1 else "middle"
            lx = x if i == 0 else x + bw if i == n - 1 else x + bw / 2
            out.append(f'<text x="{lx:.1f}" y="{H + 17}" text-anchor="{anchor}" class="ax">{label}</text>')
    out.append("</svg>")
    return "".join(out)


def table(head: list[str], rows: list[list]) -> str:
    if not rows:
        return ""
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<details><summary>Voir le tableau</summary><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></details>'


def ring_tile(label: str, ok: int, total: int, sub: str) -> str:
    frac = ok / total if total else 0
    c = 2 * 3.14159 * 26
    ring = (f'<svg viewBox="0 0 64 64" class="ring" aria-hidden="true"><circle cx="32" cy="32" r="26" fill="none" stroke="{GRID}" stroke-width="7"/>'
            f'<circle cx="32" cy="32" r="26" fill="none" stroke="url(#vg-v)" stroke-width="7" stroke-linecap="round" '
            f'stroke-dasharray="{c * frac:.1f} {c:.1f}" transform="rotate(-90 32 32)" class="bar"/></svg>')
    return (f'<div class="tile rt"><div><div class="tl">{esc(label)}</div><div class="tv">{ok}/{total}</div>'
            f'<div class="ts">{esc(sub)}</div></div>{ring}</div>')


def tile(label: str, value: str, sub: str = "") -> str:
    return f'<div class="tile"><div class="tl">{esc(label)}</div><div class="tv">{value}</div><div class="ts">{esc(sub)}</div></div>'


# ---------- Bluesky, parcours, journal ----------
FORMAT_LABELS = {"essentiel": "Carrousel du matin", "chiffre": "Le chiffre du jour", "explique": "Info expliquée",
                 "quiz": "Quiz", "outil": "Outil gratuit", "article": "Article de la semaine", "question": "Question ouverte", "soutien": "Soutien", "presentation": "Présentation", "carte": "Carte de lien (ancien format)"}


def interactions(p: dict) -> int:
    return sum(int(p.get(k) or 0) for k in ("likes", "reposts", "replies", "quotes"))


def ranking(posts: list[dict], key: str, labels: dict) -> str:
    """Moyenne d'interactions par format ou rubrique ; aucune conclusion sous 8 posts."""
    groups: dict[str, list[int]] = {}
    for p in posts:
        if p.get("format") not in ("presentation", "soutien"):
            groups.setdefault(p.get(key) or "?", []).append(interactions(p))
    n = sum(len(v) for v in groups.values())
    if n < 8 or not any(sum(v) for v in groups.values()):
        return f'<p class="na">Pas encore assez de données ({n} post(s) mesuré(s), 8 minimum).</p>'
    rows = sorted(((labels.get(k, k), sum(v) / len(v), len(v)) for k, v in groups.items()), key=lambda r: -r[1])
    tr = "".join(f"<tr><td>{esc(a)}</td><td>{c}</td><td>{str(round(b, 1)).replace('.', ',')}</td></tr>" for a, b, c in rows)
    return f"<table><thead><tr><th></th><th>Posts</th><th>Interactions / post</th></tr></thead><tbody>{tr}</tbody></table>"


def post_url(handle: str, uri: str) -> str:
    return f"https://bsky.app/profile/{handle}/post/{uri.rsplit('/', 1)[-1]}"


def bluesky_html(snap: dict, days: list[str]) -> str:
    b, handle = snap.get("bluesky") or {}, snap.get("bluesky_handle", "")
    if not handle:
        return ""
    posts = [p for p in b.get("posts", []) if p.get("uri")]
    foll = b.get("followers", {})
    cards = []
    for p in reversed(posts[-6:]):
        thumb = p.get("thumb", "")
        img = (f'<img src="{esc(thumb)}" alt="" loading="lazy">' if thumb.startswith("https://cdn.bsky.app/")
               else '<div class="noimg">sans image</div>')
        first = next((ln for ln in p.get("text", "").split("\n") if ln.strip()), "")
        cards.append(
            f'<li>{img}<div><div class="ts">{dt.date.fromisoformat(p["date"]).strftime("%d/%m")} · {esc(FORMAT_LABELS.get(p.get("format"), p.get("format", "")))}</div>'
            f'<a href="{esc(post_url(handle, p["uri"]))}" rel="noopener">{esc(first)}</a>'
            f'<div class="ts">{fmt(p.get("likes", 0))} j\'aime · {fmt(p.get("reposts", 0))} reposts · {fmt(p.get("replies", 0))} réponses · '
            f'{fmt(p.get("quotes", 0))} citations · {fmt(p.get("visits"))} visites</div></div></li>')
    rub = {r["id"]: r["label"] for r in snap["rubrics"]}
    t = snap.get("traffic") or {}
    funnel = [("Bluesky → site", t.get("bluesky_30d", 0)), ("Page Soutenir", t.get("soutenir_views", 0)), ("Partages", t.get("partages", 0)), ("Clics Ko-fi", t.get("kofi_clicks", 0))]
    return (
        f'<div class="grid"><section class="card"><h2>Derniers posts Bluesky</h2><ul class="posts">{"".join(cards) or "<li>Aucun post pour le moment.</li>"}</ul></section>'
        f'<section class="card"><h2>Abonnés Bluesky (30 jours)</h2>{columns([(d, foll.get(d)) for d in days], "abonnés") if foll else NO_DATA}'
        f'{table(["Jour", "Abonnés"], [[d, fmt(v)] for d, v in sorted(foll.items())[-30:]])}</section></div>'
        f'<div class="grid"><section class="card"><h2>Meilleur format</h2>{ranking(posts, "format", FORMAT_LABELS)}</section>'
        f'<section class="card"><h2>Meilleure rubrique</h2>{ranking(posts, "rubric", rub)}</section></div>'
        f'<section class="card" style="margin-bottom:16px"><h2>Parcours : de Bluesky au partage et au don (30 jours)</h2>'
        f'{hbars(funnel, "")if t else NO_DATA}</section>')


NO_DATA = '<p class="na">Pas encore de données.</p>'


def journal_html(entries: list[dict]) -> str:
    li = "".join(
        f'<li><div class="ts">{esc(e.get("date", ""))}</div><b>{esc(e.get("changement", ""))}</b>'
        f'<div>{esc(e.get("constat", ""))}</div><div class="ts">Hypothèse : {esc(e.get("hypothese", "—"))} · Suivi : {esc(e.get("indicateur", "—"))} · '
        f'Résultat : {esc(e.get("resultat") or "à mesurer après 7 jours")}</div></li>' for e in reversed(entries[-10:]))
    return f'<section class="card" style="margin-bottom:16px"><h2>Journal de l\'agent</h2><ul class="jr">{li or "<li>Aucune entrée.</li>"}</ul></section>'


def connections_html(snap: dict) -> str:
    st, j = snap.get("bluesky_status", {}), snap.get("journal", [])

    def when(iso: str) -> str:
        return dt.datetime.fromisoformat(iso).astimezone(PARIS).strftime("%d/%m à %H:%M") if iso else ""

    def row(name: str, part: str) -> tuple:
        x = st.get(part)
        return (name, None if not x else bool(x.get("ok")), when(x["at"]) if x else "pas encore exécuté")
    rows = [("Site", True, when(snap["generated"])),
            ("GoatCounter", snap.get("traffic") is not None, "lu à la dernière publication" if snap.get("traffic") is not None else "non lu"),
            row("Bluesky · post", "post"), row("Bluesky · profil", "profil"), row("Bluesky · statistiques", "stats"),
            ("Agent quotidien", None if not j else snap.get("agent_actif", True),
             ("en pause" if not snap.get("agent_actif", True) else f"dernière entrée : {j[-1].get('date', '')}") if j else "pas encore exécuté")]
    tr = "".join(f'<tr><td>{esc(n)}</td><td class="st {"wa" if ok is None else "ok" if ok else "ko"}">{"○ en attente" if ok is None else "✔ connecté" if ok else "✖ en erreur"}</td>'
                 f'<td>{esc(w)}</td></tr>' for n, ok, w in rows)
    return (f'<section class="card" style="margin-bottom:16px"><h2>État des connexions</h2><table><thead><tr><th>Service</th><th>État</th>'
            f'<th>Dernière exécution</th></tr></thead><tbody>{tr}</tbody></table></section>')


CSS = f"""
:root{{color-scheme:dark}}*{{box-sizing:border-box}}
body{{margin:0;min-height:100vh;color:{INK};font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
  background:radial-gradient(1200px 600px at 85% -10%,rgba(124,58,237,.45),transparent 60%),
  radial-gradient(900px 500px at -10% 30%,rgba(192,38,211,.22),transparent 60%),
  radial-gradient(800px 600px at 60% 110%,rgba(91,33,182,.35),transparent 60%),#0b0618;background-attachment:fixed}}
main{{max-width:1080px;margin:0 auto;padding:30px 18px 60px}}
a{{color:{ACCENT}}}h2{{font-size:16px;margin:0 0 12px;color:{INK};letter-spacing:.2px}}
h1{{font-size:32px;margin:0 0 4px;background:linear-gradient(90deg,#fff,#c4b5fd 45%,#e879f9);-webkit-background-clip:text;background-clip:text;color:transparent}}
.sub{{color:{MUTE};margin:0 0 24px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}}
.tile,.card{{background:{SURFACE};border:1px solid {GRID};border-radius:16px;padding:16px 18px;
  box-shadow:0 0 0 1px rgba(255,255,255,.03) inset,0 10px 40px -12px rgba(124,58,237,.45);backdrop-filter:blur(10px)}}
.tile{{position:relative;overflow:hidden}}.tile::after{{content:"";position:absolute;inset:auto -30% -60% auto;width:140px;height:140px;
  background:radial-gradient(circle,rgba(182,156,255,.28),transparent 70%)}}
.rt{{display:flex;align-items:center;justify-content:space-between;gap:8px}}.ring{{width:64px;height:64px;flex:none;position:relative;z-index:1}}
.tl{{color:{SOFT};font-size:13px}}.tv{{font-size:30px;font-weight:700;font-variant-numeric:tabular-nums;text-shadow:0 0 18px rgba(182,156,255,.55)}}.ts{{color:{MUTE};font-size:12px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,480px),1fr));gap:16px;margin-bottom:16px}}
.chart{{width:100%;height:auto;display:block;overflow:visible}}.bar{{filter:drop-shadow(0 0 5px rgba(182,156,255,.65))}}
.lab{{fill:{SOFT};font-size:12px}}.val{{fill:{INK};font-size:12px;font-variant-numeric:tabular-nums}}
.ax{{fill:{MUTE};font-size:11px}}.na{{color:{MUTE}}}
details{{margin-top:10px;color:{SOFT};font-size:13px}}summary{{cursor:pointer;color:{MUTE}}}
table{{border-collapse:collapse;width:100%;margin-top:8px}}td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid {GRID}}}
td:last-child,th:last-child{{text-align:right;font-variant-numeric:tabular-nums}}
.st{{font-weight:600}}.ok{{color:{GOOD}}}.ko{{color:{BAD}}}.wa{{color:{WARN}}}
ol.adv{{margin:0;padding-left:20px}}ol.adv li{{margin:7px 0}}.tag{{font-size:11px;color:#140a2a;border-radius:6px;padding:1px 7px;margin-right:6px;font-weight:700}}
.p1{{background:{BAD}}}.p2{{background:{WARN}}}.p3{{background:{SOFT}}}
.posts,.jr{{list-style:none;margin:0;padding:0}}.posts li{{display:flex;gap:12px;padding:10px 0;border-bottom:1px solid {GRID}}}.jr li{{padding:10px 0;border-bottom:1px solid {GRID}}}
.posts img,.noimg{{width:64px;height:80px;object-fit:cover;border-radius:8px;flex:none;border:1px solid {GRID}}}
.noimg{{display:flex;align-items:center;justify-content:center;text-align:center;font-size:11px;color:{MUTE}}}.posts a,.jr li{{overflow-wrap:anywhere}}
.chk li{{list-style:none;margin:5px 0}}.chk{{padding:0;margin:0}}
"""


def page(snap: dict, hist: list[dict]) -> str:
    t = snap.get("traffic")
    today = dt.date.fromisoformat(snap["date"])
    days = [(today - dt.timedelta(days=i)).isoformat() for i in range(29, -1, -1)]
    if t:
        daily = t["daily"]
        y = daily.get((today - dt.timedelta(days=1)).isoformat())
        w7 = sum(daily.get((today - dt.timedelta(days=i)).isoformat(), 0) for i in range(7))
        tiles = (tile("Visites hier", fmt(y)), tile("Visites, 7 jours", fmt(w7)), tile("Visites, 30 jours" + (" (dernier relevé)" if t.get("stale") else ""), fmt(t.get("total_30d"))))
        visit_series = [(d, daily.get(d, 0)) for d in days]
    else:
        tiles = (tile("Visites, 30 jours", "—", "mesure non branchée"),)
        visit_series = []
    feeds_ok = sum(f["ok"] for f in snap["feeds"])
    tiles += (tile("Titres dans le fil", fmt(snap["items"]), "sur 3 jours glissants"),
              ring_tile("Sources en service", feeds_ok, len(snap["feeds"]), "flux RSS lus ce matin"))

    foll = (snap.get("bluesky") or {}).get("followers", {})
    if foll:
        last = max(foll)
        ref = [d for d in foll if d <= (dt.date.fromisoformat(last) - dt.timedelta(days=7)).isoformat()]
        delta = foll[last] - foll[max(ref)] if ref else None
        tiles += (tile("Abonnés Bluesky", fmt(foll[last]), f"{delta:+d} en 7 jours" if delta is not None else "évolution dans 7 jours"),)
    if t:
        tiles += (tile("Clics vers Ko-fi", fmt(t.get("kofi_clicks", 0)), "30 jours"),)

    by_day = {h["date"]: h for h in hist}
    item_series = [(d, by_day[d]["items"] if d in by_day else None) for d in days]

    rub_rows = [(r["label"], r["n"]) for r in snap["rubrics"]]
    src_rows = sorted(((s, n) for s, n in snap["sources"].items()), key=lambda x: -x[1])
    feeds_html = "".join(
        f'<tr><td>{esc(f["name"])}</td><td class="st {"ok" if f["ok"] else "ko"}">{"✔ en service" if f["ok"] else "✖ en panne"}</td><td>{fmt(f["n"])}</td></tr>'
        for f in snap["feeds"])
    adv = "".join(f'<li><span class="tag p{a["p"]}">{["", "Urgent", "Important", "Utile"][a["p"]]}</span>{esc(a["t"])}</li>' for a in snap["advice"]) \
        or "<li>Rien d'urgent : tout est en place.</li>"
    chk = "".join(f'<li><span class="{"ok" if v else "wa"}">{"✔" if v else "○"}</span> {esc(k)}</li>' for k, v in snap["setup"].items())

    traffic_cards = ""
    if t:
        traffic_cards = (
            f'<div class="grid"><section class="card"><h2>Pages les plus lues (30 jours)</h2>{hbars([(p["title"] or p["path"], p["count"]) for p in t["pages"][:8]], "vues")}'
            f'{table(["Page", "Vues"], [[esc(p["path"]), fmt(p["count"])] for p in t["pages"]])}</section>'
            f'<section class="card"><h2>D\'où viennent les visiteurs</h2>{hbars([(r["name"], r["count"]) for r in t["refs"][:8]], "visites")}'
            f'{table(["Provenance", "Visites"], [[esc(r["name"]), fmt(r["count"])] for r in t["refs"]])}</section></div>')

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data: https://cdn.bsky.app">
<meta name="referrer" content="no-referrer">
<title>Tableau de bord · Meridio</title><style>{CSS}</style></head>
<body><svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<linearGradient id="vg-h" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{ACCENT_DEEP}"/><stop offset="1" stop-color="#e3d7ff"/></linearGradient>
<linearGradient id="vg-v" x1="0" x2="0" y1="1" y2="0"><stop offset="0" stop-color="{ACCENT_DEEP}"/><stop offset="1" stop-color="#e3d7ff"/></linearGradient>
</defs></svg><main>
<h1>Tableau de bord</h1>
<p class="sub">Mis à jour le {esc(snap["generated_fr"])}, chaque matin. <a href="./">← Retour au site</a> · <a href="metrics.json">données brutes (JSON)</a></p>
<div class="tiles">{"".join(tiles)}</div>
<section class="card" style="margin-bottom:16px"><h2>À faire en priorité pour gagner en audience et en revenus</h2><ol class="adv">{adv}</ol></section>
<section class="card" style="margin-bottom:16px"><h2>Visites par jour (30 derniers jours)</h2>{columns(visit_series, "visites")}
{table(["Jour", "Visites"], [[d, fmt(v)] for d, v in visit_series if v])}</section>
{traffic_cards}
{bluesky_html(snap, days)}
{journal_html(snap.get("journal", []))}
{connections_html(snap)}
<div class="grid">
<section class="card"><h2>Titres du fil par rubrique</h2>{hbars(rub_rows, "titres")}{table(["Rubrique", "Titres"], [[esc(a), fmt(b)] for a, b in rub_rows])}</section>
<section class="card"><h2>Titres du fil par source</h2>{hbars(src_rows, "titres")}{table(["Source", "Titres"], [[esc(a), fmt(b)] for a, b in src_rows])}</section>
</div>
<div class="grid">
<section class="card"><h2>Titres dans le fil, jour par jour</h2>{columns(item_series, "titres")}</section>
<section class="card"><h2>Santé des flux</h2><table><thead><tr><th>Source</th><th>État</th><th>Titres lus</th></tr></thead><tbody>{feeds_html}</tbody></table></section>
</div>
<section class="card"><h2>Mise en place</h2><ul class="chk">{chk}</ul></section>
</main></body></html>
"""


def run(*, root: Path, dist: Path, cfg: dict, items: list, feeds: list, rubrics: dict, now: dt.datetime, fr_date) -> None:
    today = now.astimezone(dt.timezone.utc).date()
    rub_n = {k: 0 for k in rubrics}
    src_n: dict[str, int] = {}
    for it in items:
        rub_n[it["r"]] = rub_n.get(it["r"], 0) + 1
        src_n[it["s"]] = src_n.get(it["s"], 0) + 1
    sup = cfg.get("support", {})

    def load(name, default):
        try:
            return json.loads((root / "data" / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default
    bsky = load("bluesky-history.json", {})
    journal = load("journal-agent.json", [])
    snap = {
        "date": today.isoformat(),
        "generated": now.isoformat(timespec="minutes"),
        "generated_fr": fr_date(now, hour=True),
        "items": len(items),
        "rubrics": [{"id": k, "label": v[0], "n": rub_n.get(k, 0)} for k, v in rubrics.items()],
        "sources": src_n,
        "feeds": feeds,
        "traffic": goatcounter(cfg.get("goatcounter_code", "").strip(), os.environ.get("GOATCOUNTER_TOKEN", "").strip(), today),
        "bluesky_handle": (cfg.get("bluesky_did") or cfg.get("bluesky_handle") or "").strip().lstrip("@"),
        "bluesky": bsky,
        "bluesky_status": load("bluesky-status.json", {}),
        "journal": journal if isinstance(journal, list) else [],
        "agent_actif": cfg.get("agent_actif") is not False,
        "setup": {
            "Site en ligne et mis à jour chaque jour": True,
            "Mesure d'audience GoatCounter": bool(cfg.get("goatcounter_code")),
            "Lecture du trafic par le tableau de bord (GOATCOUNTER_TOKEN)": bool(os.environ.get("GOATCOUNTER_TOKEN")),
            "Google Search Console": bool(cfg.get("google_site_verification")),
            "Bing Webmaster Tools": bool(cfg.get("bing_site_verification") or cfg.get("bing_connecte")),
            "Dons Ko-fi": bool(sup.get("kofi")),
            "Dons Liberapay": bool(sup.get("liberapay")),
            "Paiement Stripe / Meridio+": bool(sup.get("stripe_payment_link") or sup.get("premium_newsletter")),
            "Identité de l'éditeur (obligatoire dès les premiers revenus)": bool(cfg.get("editor", {}).get("name")),
        },
    }
    by_day_visits = (snap["traffic"] or {}).get("bluesky_by_day")
    if by_day_visits is not None and feeds:
        for p in bsky.get("posts", []):
            if "utm_campaign" in p.get("link", "") and (today - dt.date.fromisoformat(p["date"])).days <= 28:
                p["visits"] = by_day_visits.get(p["date"], 0)
        (root / "data" / "bluesky-history.json").write_text(json.dumps(bsky, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    snap["advice"] = advice(cfg, snap)

    data = root / "data"
    hist_p = data / "metrics-history.json"
    hist = json.loads(hist_p.read_text(encoding="utf-8")) if hist_p.exists() else []
    day = today.isoformat()
    t = snap["traffic"]
    if feeds:  # pas d'entrée d'historique pour un build hors ligne
        row = {"date": day, "items": len(items), "feeds_ok": sum(f["ok"] for f in feeds), "feeds": len(feeds),
               "rub": {r["id"]: r["n"] for r in snap["rubrics"]},
               "visits_yesterday": t["daily"].get((today - dt.timedelta(days=1)).isoformat()) if t else None,
               "visits_30d": t.get("total_30d") if t else None}
        hist = [h for h in hist if h["date"] != day] + [row]
        hist = sorted(hist, key=lambda h: h["date"])[-180:]
        hist_p.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
        (data / "metrics-latest.json").write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    elif (data / "metrics-latest.json").exists():
        prev = json.loads((data / "metrics-latest.json").read_text(encoding="utf-8"))
        snap["feeds"], snap["traffic"] = prev.get("feeds", []), prev.get("traffic")
        snap["advice"] = advice(cfg, snap)

    (dist / "metrics.json").write_text(json.dumps({"latest": snap, "history": hist}, ensure_ascii=False), encoding="utf-8")
    (dist / "tableau-de-bord.html").write_text(page(snap, hist), encoding="utf-8")
    print(f"  Tableau de bord : {len(snap['advice'])} piste(s) d'amélioration, trafic {'lu' if t else 'non branché'}")
