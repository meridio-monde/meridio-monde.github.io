"""Articles hebdomadaires : un fichier JSON par article dans content/articles/ (modèle : README.md, « Article du lundi »).

Charte : publication automatique réservée aux sujets non sensibles, confirmés par au moins deux sources.
Un fichier non conforme est écarté avec un message ; il ne bloque jamais la publication du site.
Contrôle seul : python3 scripts/articles.py
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

import bluesky as B

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "content" / "articles"
RUBRICS_OK = {"macroeconomie": "decryptage-taux", "marches": "marches-14-dec", "entreprises": "stellantis",
              "technologie": "nvidia-controles", "energie-climat": "cop31", "sciences": "bepicolombo"}  # rubrique -> vue orbitale
TYPES = {"fait": "", "declaration": "Déclaration", "analyse": "Analyse"}
SENSITIVE = set("guerre guerres attentat attentats election elections scrutin mort morts victime victimes otage otages bombardement "
                "bombardements missile missiles seisme catastrophe epidemie vaccin viol meurtre accuse accusee accuses mis-en-examen".split())
ORIGIN = "Rédigé par une intelligence artificielle à partir des sources citées, sans relecture humaine avant publication."
CAPTION = ('<p class="cap"><span><b>Illustration.</b> Vue orbitale reconstituée par Meridio d\'après l\'imagerie NASA (domaine public). Elle ne montre pas '
           'l\'événement. · <a href="https://visibleearth.nasa.gov/collection/1484/blue-marble" rel="noopener" target="_blank">source et licence</a></span></p>')
esc = lambda s: html.escape(str(s or ""), quote=True)
PROV = f'<span class="prov auto_strict" title="{esc(ORIGIN)}"><i aria-hidden="true"></i>Synthèse automatique</span>'


def day_fr(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {B.MONTHS[d.month - 1]} {d.year}"


def domain(url: str) -> str:
    return ".".join((urlsplit(url).hostname or "").split(".")[-2:])


def check(a: dict, slug: str) -> list[str]:
    e = []
    try:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            e.append("nom de fichier : minuscules, chiffres et tirets seulement")
        if a["rubrique"] not in RUBRICS_OK:
            e.append("rubrique soumise à validation humaine ou inconnue")
        if not 20 <= len(a["titre"]) <= 110:
            e.append("titre : 20 à 110 caractères")
        if not 80 <= len(a["chapo"]) <= 260:
            e.append("chapô : 80 à 260 caractères")
        words = set(re.findall(r"[a-z]+", B.plain(a["titre"] + " " + a["chapo"])))
        if words & SENSITIVE or B.is_drama(a["titre"]):
            e.append("sujet sensible : validation humaine obligatoire")
        if dt.date.fromisoformat(a["date"]) > dt.datetime.now(B.PARIS).date():
            e.append("date dans le futur")
        src = a["sources"]
        if any(urlsplit(s["url"]).scheme != "https" or not s["nom"] for s in src):
            e.append("source sans nom ou sans lien https")
        for s in src:
            dt.date.fromisoformat(s["date"])
        if len({domain(s["url"]) for s in src}) < 2:
            e.append("au moins deux sources de sites différents")
        n = 0
        for sec in a["sections"]:
            if not sec["titre"]:
                e.append("section sans titre")
            for p in sec["paragraphes"]:
                n += len(p["texte"].split())
                if p["type"] not in TYPES:
                    e.append(f"type de paragraphe inconnu : {p['type']}")
                if p["type"] != "analyse" and not (p.get("sources") and all(1 <= i <= len(src) for i in p["sources"])):
                    e.append("fait ou déclaration sans numéro de source valide : " + p["texte"][:50])
        if not 250 <= n <= 1200:
            e.append(f"longueur : {n} mots (250 à 1200)")
        if not a["important"] or not a["ensuite"] or not 2 <= len(a["comprendre"]) <= 5:
            e.append("encadrés « important », « ensuite » et « comprendre » (2 à 5 points) requis")
        for c in a.get("chiffres", []):
            if not c["valeur"] or not c["legende"]:
                e.append("chiffre sans légende")
    except (KeyError, TypeError, ValueError, AttributeError) as x:
        e.append(f"champ manquant ou invalide : {x!r}")
    return e


def load() -> list[tuple[str, dict]]:
    out = []
    for f in sorted(DIR.glob("*.json")):
        try:
            a = json.loads(f.read_text(encoding="utf-8"))
            errors = check(a, f.stem)
        except ValueError as x:
            errors = [f"JSON illisible : {x}"]
        if errors:
            print(f"  ! article écarté {f.name} : " + " ; ".join(errors), file=sys.stderr)
        else:
            out.append((f.stem, a))
    return sorted(out, key=lambda t: t[1]["date"], reverse=True)


def _kick(a, rubrics, link=False):
    lab = esc(rubrics[a["rubrique"]][0])
    tag = f'<a class="rubtag" href="#{a["rubrique"]}">{lab}</a>' if link else f'<span class="rubtag">{lab}</span>'
    return f'<div class="kick" style="--rc:{rubrics[a["rubrique"]][1]}">{tag}<span class="fmt decryptage">Décryptage</span><span class="dot">{day_fr(a["date"])}</span></div>'


def page(a: dict, rubrics: dict, contact: str, fiches: dict) -> str:
    label, color = rubrics[a["rubrique"]]
    img = RUBRICS_OK[a["rubrique"]]
    body, first, words = "", True, 0
    for sec in a["sections"]:
        body += f'<h2>{esc(sec["titre"])}</h2>'
        for p in sec["paragraphes"]:
            words += len(p["texte"].split())
            cls = {"fait": "fait", "declaration": "decl", "analyse": "analyse"}[p["type"]]
            tg = f'<span class="tg">{TYPES[p["type"]]}</span>' if TYPES[p["type"]] else ""
            refs = "".join(f'<sup><a href="{esc(a["sources"][i - 1]["url"])}" rel="noopener" target="_blank" title="{esc(a["sources"][i - 1]["nom"])}">[{i}]</a></sup>'
                           for i in p.get("sources", []))
            body += f'<p class="blk {cls}{" first" if first and cls == "fait" else ""}">{tg}{esc(p["texte"])}{refs}</p>'
            first = False
    srcs = "".join(f'<li><a href="{esc(s["url"])}" rel="noopener" target="_blank"><span>[{i}] {esc(s["nom"])}<small>{day_fr(s["date"])}</small></span></a></li>'
                   for i, s in enumerate(a["sources"], 1))
    keyf = "".join(f'<div><b>{esc(c["valeur"])}</b><span>{esc(c["legende"])}</span></div>' for c in a.get("chiffres", [])[:4])
    links = "".join(f'<a href="#{esc(f)}">{esc(fiches[f])}</a>' for f in a.get("fiches", []) if f in fiches)
    fix = "".join(f'<p class="small"><b>Correction du {day_fr(c["date"])}.</b> {esc(c["texte"])}</p>' for c in a.get("corrections", []))
    h4 = '<h4 style="font-family:var(--h);font-size:15px;margin:0 0 10px">'
    return (f'<article class="view art" style="--rc:{color}"><div class="ahero"><div class="bg" data-par="0.12"><img alt="Vue de la Terre en orbite, reconstituée d\'après '
            f'l\'imagerie de la NASA" decoding="async" fetchpriority="high" height="900" loading="eager" src="img/orb/{img}.jpg" width="1600"/></div></div>'
            f'<header>{_kick(a, rubrics, True)}<h1>{esc(a["titre"])}</h1><p class="chapo">{esc(a["chapo"])}</p><div class="meta"><span>Publié le <b>{day_fr(a["date"])}</b></span>'
            f'<span><b>{max(1, round(words / 220))} min</b> de lecture</span><span><b>{len(a["sources"])}</b> sources</span><span>{PROV}</span></div></header>{CAPTION}'
            f'<div class="agrid"><div class="body"><div class="provbox"><b>Synthèse automatique.</b> {ORIGIN} <a href="#charte">Notre charte</a></div>'
            '<p aria-label="Légende" class="legend"><span class="f">Fait établi</span><span class="d">Déclaration</span><span class="a">Analyse ou hypothèse</span></p>'
            f'{body}<section class="encad why"><h3>Pourquoi c\'est important</h3><p>{esc(a["important"])}</p></section>'
            f'<section class="encad next"><h3>Et maintenant ?</h3><p class="lab">Analyse et hypothèses, pas des faits établis</p><p>{esc(a["ensuite"])}</p></section>'
            '<section style="margin-top:34px"><h2>Sources</h2><p class="small">Les liens mènent aux publications d\'origine. Meridio résume avec ses propres mots et ne reproduit pas les articles.</p>'
            f'<ul class="srcs">{srcs}</ul>{fix}<p class="small">Une erreur ? Signalez-la via {contact}. Les corrections sont signalées dans l\'article.</p></section></div>'
            f'<aside class="aside">{f"<div class=keyf>{keyf}</div>" if keyf else ""}<section class="encad" style="margin-top:0"><h3>Ce qu\'il faut comprendre</h3><ul>'
            + "".join(f"<li>{esc(x)}</li>" for x in a["comprendre"]) + '</ul></section>'
            + (f'{h4}Pour aller plus loin</h4><div class="chips">{links}</div>' if links else "")
            + f'<p class="small" style="margin-top:22px"><a href="#{a["rubrique"]}" style="color:var(--rc)">Toute la rubrique {esc(label)} →</a></p></aside></div></article>')


def apply(P: dict, rubrics: dict, contact: str) -> dict:
    """Ajoute les pages, la mise en avant sur la une et les listes de rubrique. Renvoie {page: image}."""
    arts = load()
    fiches = {k: v["t"].split(" · ")[0] for k, v in P.items() if k.startswith("comprendre-")}
    images = {}
    for slug, a in reversed(arts):
        pid = "a-" + slug
        if pid in P:
            print(f"  ! article écarté {slug} : cette adresse existe déjà", file=sys.stderr)
            continue
        P[pid] = {"t": a["titre"] + " · Meridio", "h": page(a, rubrics, contact, fiches), "outils": a.get("outils", []), "titre": a["titre"]}
        img = RUBRICS_OK[a["rubrique"]]
        images[pid] = f"img/orb/{img}.jpg"
        card = (f'<div data-subs="[]"><a class="ra" href="#{pid}" style="--rc:{rubrics[a["rubrique"]][1]}"><div class="cv"><img alt="" decoding="async" height="405" loading="lazy" '
                f'src="img/orb/{img}-s.jpg" width="720"/></div><div>{_kick(a, rubrics)}<h3>{esc(a["titre"])}</h3><p>{esc(a["chapo"])}</p><div class="src1">{PROV}</div></div></a></div>')
        r = P[a["rubrique"]]
        r["h"] = r["h"].replace('id="rlist">', 'id="rlist">' + card, 1)
        r["h"] = re.sub(r'(data-sub="" type="button">Tout <span class="n">)(\d+)', lambda m: m.group(1) + str(int(m.group(2)) + 1), r["h"], count=1)
    if images:
        slug, a = next((s, x) for s, x in arts if "a-" + s in images)
        color = rubrics[a["rubrique"]][1]
        lead = (f'<section aria-labelledby="lt" class="lead" id="grand-sujet" style="--rc:{color}"><div class="bg" data-par="0.12"><img alt="Vue de la Terre en orbite, reconstituée '
                f'd\'après l\'imagerie de la NASA" decoding="async" height="900" loading="lazy" src="{images["a-" + slug]}" width="1600"/></div><div class="wrap" style="width:100%"><div class="in">'
                f'<p class="eyebrow" style="color:{color}">L\'article de la semaine</p>{_kick(a, rubrics, True)}<h2 id="lt"><a href="#a-{slug}">{esc(a["titre"])}</a></h2>'
                f'<p class="chapo">{esc(a["chapo"])}</p><p class="small meta">Publié le {day_fr(a["date"])} · {PROV}</p><a class="go" href="#a-{slug}">Lire l\'article '
                '<span aria-hidden="true">→</span></a></div></div><p class="credit">Illustration : vue orbitale reconstituée d\'après l\'imagerie de la NASA.</p></section>')
        u = P["une"]["h"]
        # le dossier précédent (G20) reste accessible dans « Nos dossiers »
        P["une"]["h"] = re.sub(r'<section aria-labelledby="lt" class="lead".*?</section>', lambda m: lead, u, count=1, flags=re.S)
    return images


if __name__ == "__main__":
    files = list(DIR.glob("*.json"))
    ok = load()
    print(f"{len(ok)} article(s) conforme(s) sur {len(files)}")
    sys.exit(len(ok) != len(files))
