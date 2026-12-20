"""Tableau de bord de Meridio : métriques du fil, santé des flux, trafic (GoatCounter) et pistes d'amélioration.

Produit :
  data/metrics-latest.json   instantané du jour (lu par l'agent hebdomadaire)
  data/metrics-history.json  une ligne par jour, 180 jours
  dist/tableau-de-bord.html  page visuelle, non indexée
  dist/metrics.json          même contenu que metrics-latest, en ligne
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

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
def goatcounter(code: str, token: str, today: dt.date) -> dict | None:
    if not (code and token):
        return None
    start = (today - dt.timedelta(days=30)).isoformat()
    end = today.isoformat()

    def api(path, **q):
        q.update(start=start, end=end)
        req = urllib.request.Request(f"https://{code}.goatcounter.com/api/v0/{path}?{urllib.parse.urlencode(q)}",
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                                              "User-Agent": "meridio-dashboard"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {e.code} sur {path} : {body}") from None

    out = {"daily": {}, "pages": [], "refs": []}
    try:
        tot = api("stats/total")
        for s in tot.get("stats", []):
            out["daily"][s.get("day", "")[:10]] = int(s.get("daily", 0))
        out["total_30d"] = int(tot.get("total", sum(out["daily"].values())))
    except Exception as e:
        print(f"  ! GoatCounter total : {e}"[:400], file=sys.stderr)
        if "HTTP 404" not in str(e):
            return None
        out["total_30d"] = 0  # compte branché, aucune visite enregistrée pour l'instant
    try:
        out["pages"] = [{"path": h.get("path", ""), "title": h.get("title", ""), "count": int(h.get("count", 0))}
                        for h in api("stats/hits", limit=10).get("hits", [])]
    except Exception as e:
        print(f"  ! GoatCounter pages : {e}"[:200], file=sys.stderr)
    try:
        out["refs"] = [{"name": r.get("name") or "(direct)", "count": int(r.get("count", 0))}
                       for r in api("stats/toprefs", limit=10).get("stats", [])]
    except Exception as e:
        print(f"  ! GoatCounter provenances : {e}"[:200], file=sys.stderr)
    return out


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
        tiles = (tile("Visites hier", fmt(y)), tile("Visites, 7 jours", fmt(w7)), tile("Visites, 30 jours", fmt(t.get("total_30d"))))
        visit_series = [(d, daily.get(d, 0)) for d in days]
    else:
        tiles = (tile("Visites, 30 jours", "—", "mesure non branchée"),)
        visit_series = []
    feeds_ok = sum(f["ok"] for f in snap["feeds"])
    tiles += (tile("Titres dans le fil", fmt(snap["items"]), "sur 3 jours glissants"),
              ring_tile("Sources en service", feeds_ok, len(snap["feeds"]), "flux RSS lus ce matin"))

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
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:">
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
    snap = {
        "date": today.isoformat(),
        "generated": now.isoformat(timespec="minutes"),
        "generated_fr": fr_date(now, hour=True),
        "items": len(items),
        "rubrics": [{"id": k, "label": v[0], "n": rub_n.get(k, 0)} for k, v in rubrics.items()],
        "sources": src_n,
        "feeds": feeds,
        "traffic": goatcounter(cfg.get("goatcounter_code", "").strip(), os.environ.get("GOATCOUNTER_TOKEN", "").strip(), today),
        "setup": {
            "Site en ligne et mis à jour chaque jour": True,
            "Mesure d'audience GoatCounter": bool(cfg.get("goatcounter_code")),
            "Lecture du trafic par le tableau de bord (GOATCOUNTER_TOKEN)": bool(os.environ.get("GOATCOUNTER_TOKEN")),
            "Google Search Console": bool(cfg.get("google_site_verification")),
            "Bing Webmaster Tools": bool(cfg.get("bing_site_verification")),
            "Dons Ko-fi": bool(sup.get("kofi")),
            "Dons Liberapay": bool(sup.get("liberapay")),
            "Paiement Stripe / Meridio+": bool(sup.get("stripe_payment_link") or sup.get("premium_newsletter")),
            "Identité de l'éditeur (obligatoire dès les premiers revenus)": bool(cfg.get("editor", {}).get("name")),
        },
    }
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
