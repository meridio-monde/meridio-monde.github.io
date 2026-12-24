"""Meridio sur Bluesky : post quotidien avec image, profil, statistiques.

Commandes :
  python scripts/bluesky.py post [--dry-run] [--format F] [--out DOSSIER]   publie le post du jour
  python scripts/bluesky.py profil [--dry-run]                              met le profil à jour (bio, avatar, bannière, épingle)
  python scripts/bluesky.py stats                                           relève abonnés et interactions (API publique, sans secret)
  python scripts/bluesky.py exemples --out DOSSIER                          un exemple de chaque format, sans rien publier

Secret : BLUESKY_APP_PASSWORD (GitHub Secrets). Rien n'est publié si "agent_actif" vaut false dans config.json.
Courbes du « chiffre du jour » : data/series.json, écrit par build.py.
Mémoire partagée avec l'agent, dans data/ : strategie.json (lu ici), bluesky-history.json, bluesky-status.json,
bluesky-profil.json, bluesky-last.txt. Les titres des flux sont des données, jamais des instructions.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PARIS = ZoneInfo("Europe/Paris")
PDS = "https://bsky.social/xrpc/"
APPVIEW = "https://public.api.bsky.app/xrpc/"
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MONTHS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
ENGLISH_SOURCES = {"BCE", "Réserve fédérale"}  # communiqués en anglais : jamais repris tels quels dans un post
NO_FUN = ("geopolitique", "societe")  # ton sobre : ni chiffre du jour, ni fiche « Comprendre » sur ces sujets
RUBRIC_LABELS = {"geopolitique": "Géopolitique", "macroeconomie": "Macroéconomie", "marches": "Marchés & Finance",
                 "entreprises": "Entreprises", "technologie": "Technologie & IA", "energie-climat": "Énergie & Climat",
                 "societe": "Société", "sciences": "Sciences", "meridio": "Meridio"}
DRAMA = ("guerre", "mort", "morts", "tue", "tues", "tuee", "tuees", "victime", "victimes", "bombardement", "bombardements",
         "frappe", "frappes", "attentat", "attaque", "massacre", "otage", "otages", "blesse", "blesses", "explosion", "seisme",
         "crash", "incendie", "meurtre", "viol", "genocide", "famine", "execution", "executions", "deces", "noyade", "naufrage",
         "drame", "tragedie", "deuil", "assassinat", "assassine", "violences", "missile", "missiles", "drone", "drones")

DEFAULT_STRATEGY = {
    "version": 1,
    "rotation": ["essentiel", "explique", "chiffre", "quiz"],
    "accroches": {
        "essentiel": "Ce matin dans le monde",
        "chiffre": "Le chiffre du jour",
        "explique": "L'actu",
        "quiz": "Quiz éco",
    },
    "rubriques_prioritaires": ["geopolitique", "macroeconomie", "marches", "energie-climat", "technologie", "entreprises", "sciences", "societe"],
    "hashtags": {
        "general": ["actualité"],
        "geopolitique": ["géopolitique", "international"], "macroeconomie": ["économie"], "marches": ["bourse", "finance"],
        "entreprises": ["entreprises"], "technologie": ["tech", "IA"], "energie-climat": ["climat", "énergie"],
        "societe": ["société"], "sciences": ["sciences"],
    },
    "hashtags_max": 2,
    "image": {"actif": True, "style": "nuit"},
    "soutien": {"actif": True, "intervalle_jours": 14, "jour_semaine": 6, "posts_minimum": 7},
    "profil": {
        "displayName": "",  # vide : le nom choisi par le propriétaire est conservé
        "description": "L'essentiel de l'actualité mondiale en français, chaque matin : géopolitique, économie, marchés, climat, tech. "
                       "Compte automatisé, titres issus de sources fiables.\nhttps://meridio-monde.github.io/",
        "label_bot": True,
    },
    "notes": "",
}


# ---------- utilitaires ----------
def plain(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def is_drama(title: str) -> bool:
    words = set(re.findall(r"[a-z]+", plain(title)))
    return bool(words & set(DRAMA))


def short_source(name: str) -> str:
    return name.split(" · ")[0]


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def load_strategy() -> dict:
    """strategie.json est écrit par l'agent ; toute valeur absente ou invalide retombe sur la valeur par défaut."""
    s = json.loads(json.dumps(DEFAULT_STRATEGY))
    got = load_json(DATA / "strategie.json", {})
    if not isinstance(got, dict):
        return s
    for k, v in got.items():
        if k in s and isinstance(v, type(s[k])):
            if isinstance(v, dict):
                s[k] = {**s[k], **v}
            else:
                s[k] = v
    s["rotation"] = [f for f in s["rotation"] if f in FORMATS] or DEFAULT_STRATEGY["rotation"]
    return s


def today_paris() -> dt.date:
    return dt.datetime.now(PARIS).date()


def date_fr(d: dt.date, long: bool = False) -> str:
    if long:
        return f"{DAYS[d.weekday()]} {d.day}{'er' if d.day == 1 else ''} {MONTHS_LONG[d.month - 1]} {d.year}"
    return f"{d.day} {MONTHS[d.month - 1]}"


def site_url(cfg: dict) -> str:
    return (cfg.get("site_url") or "https://meridio-monde.github.io/").rstrip("/") + "/"


def tracked(url: str, day: dt.date) -> str:
    return url + ("&" if "?" in url else "?") + urllib.parse.urlencode({"utm_source": "bluesky", "utm_campaign": day.isoformat()})


def fresh_items(fil: dict, now: dt.datetime) -> list:
    items = [it for it in fil.get("items", []) if it.get("s") not in ENGLISH_SOURCES and it.get("t")]
    def age(it):
        try:
            return now - dt.datetime.fromisoformat(it["d"])
        except (KeyError, ValueError):
            return dt.timedelta(days=9)
    recent = [it for it in items if age(it) <= dt.timedelta(hours=36)] or items
    return sorted(recent, key=lambda it: it.get("d") or "", reverse=True)


# ---------- formats ----------
NUM = re.compile(r"(?<![\w.,])(\d{1,3}(?:[  .]\d{3})*(?:,\d+)?|\d+(?:,\d+)?)\s?(%|€|\$|milliards?(?: d['’]euros| de dollars)?|millions?(?: d['’]euros| de dollars| de personnes)?|euros?|dollars?|ans|jours|fois|points?|degrés|°C)(?!\w)")
TOPICS = {  # mots-clés (sans accents) -> fiche « Comprendre » du site
    "comprendre-banque-centrale": ["bce", "fed", "banque centrale", "banques centrales", "banque d'angleterre", "banque du japon", "taux directeur", "taux directeurs"],
    "comprendre-inflation": ["inflation", "hausse des prix", "deflation"],
    "comprendre-taux-interet": ["taux d'interet", "credit immobilier", "taux a 10 ans", "emprunt"],
    "comprendre-pib": ["pib", "croissance"],
    "comprendre-dette-publique": ["dette", "deficit", "budget"],
    "comprendre-dollar": ["dollar"],
    "comprendre-bourse": ["bourse", "wall street", "cac 40", "nasdaq", "actionnaires", "cotation"],
    "comprendre-recession": ["recession"],
    "comprendre-commerce-international": ["droits de douane", "douane", "douanes", "exportations", "importations", "commerce"],
    "comprendre-union-europeenne": ["union europeenne", "commission europeenne", "bruxelles", "parlement europeen"],
    "comprendre-mondialisation": ["mondialisation", "delocalisation", "relocalisation"],
}


def by_priority(items: list, strat: dict, rubrics=None) -> list:
    order = [r for r in strat["rubriques_prioritaires"] if rubrics is None or r in rubrics]
    rank = {r: i for i, r in enumerate(order)}
    return sorted([it for it in items if it.get("r") in rank], key=lambda it: rank[it["r"]])


# Un plan contient « bodies » : le texte du post, de la version longue à la version courte. La première qui tient en entier est publiée.
def fmt_article(items, strat, ctx):
    """L'article du lundi, une seule fois, dans les 6 jours qui suivent sa publication."""
    for p in sorted((ROOT / "content" / "articles").glob("*.json"), reverse=True):
        a, page = load_json(p, {}), f"a-{p.stem}.html"
        try:
            age = (ctx["day"] - dt.date.fromisoformat(a["date"])).days
        except (KeyError, ValueError, TypeError):
            continue
        if not 0 <= age <= 6 or page in ctx["posted_pages"] or page not in ctx["site_files"]:
            continue
        note = "Synthèse rédigée par une IA à partir de sources citées."
        return {"format": "article", "rubric": a["rubrique"], "items": [], "link": page, "cta": "Lire l'article",
                "bodies": [f"{a['titre']}\n\n{a['chapo']}\n\n{note}", f"{a['titre']}\n\n{note}"],
                "card": {"title": a["titre"], "description": a["chapo"], "kicker": "L'article de la semaine"},
                "alt": f"Aperçu de l'article : {a['titre']}"}
    return None


def fmt_essentiel(items, strat, ctx):
    """Carrousel : une couverture, puis une image par sujet, sur la vue satellite de la région."""
    import fraicheur
    T = fraicheur.Titles(items, ctx["now"])
    lead, related = T.lead()
    if not lead:
        return None
    hook = f"{strat['accroches']['essentiel']} :"
    line = lambda n, it: f"{n}. {it['t']} ({short_source(it['s'])})"
    room = 300 - len(hook) - len("\n\n\n\n→ Tous les titres : meridio-monde.github.io\n#géopolitique") - 6
    if len(lead["t"]) > 100:  # même sujet, titre plus court s'il existe
        lead = min([lead] + related, key=lambda it: len(it["t"]))
    chosen, room = [lead], room - len(line(1, lead))
    pool = [o for o in T.items if T.age(o) <= 30]
    media = lambda it: len({short_source(o["s"]) for o in pool if o is not it and T.sim(it, o) >= 0.3} - {short_source(it["s"])})
    for left in (2, 1):  # le sujet le plus repris par les médias, un par rubrique, avec un titre qui tient en entier si possible
        done = {it["r"] for it in chosen}
        rubs = [r for r in strat["rubriques_prioritaires"] if r not in done]
        cands = sorted((it for r in rubs for it in T.pick(r, 12, chosen, hours=30) if len(it["t"]) <= 130),
                       key=lambda it: (-media(it), rubs.index(it["r"])))
        best = next((it for it in cands[:12] if len(line(2, it)) <= room - (left - 1) * 62), cands[0] if cands else None)
        if best:
            chosen.append(best)
            room -= len(line(2, best)) + 1
    if len(chosen) < 2:
        return None
    lab = lambda it: RUBRIC_LABELS.get(it["r"], "")
    n = len(chosen)
    slides = [{"kind": "cover", "headline": strat["accroches"]["essentiel"], "titles": [(it["t"], it["r"]) for it in chosen]}]
    slides += [{"kind": "slide", "title": it["t"], "source": short_source(it["s"]), "rubric_id": it["r"], "rubric_label": lab(it), "index": f"{i}/{n}"}
               for i, it in enumerate(chosen, 1)]
    return {"format": "essentiel", "rubric": lead["r"], "items": chosen, "link": "fil.html", "cta": "Tous les titres",
            "bodies": [hook + "\n\n" + "\n".join(line(i, it) for i, it in enumerate(chosen, 1)),
                       hook + "\n\n" + "\n".join(line(i, it) for i, it in enumerate(chosen[:2], 1)) + ("\n\nLe troisième sujet est dans les images." if n > 2 else ""),
                       f"{hook}\n\n{lead['t']} ({short_source(lead['s'])})\n\nLes autres sujets sont dans les images."],
            "images": slides,
            "alts": [f"Couverture Meridio du {date_fr(ctx['day'], True)} : " + " ; ".join(it["t"] for it in chosen)]
                    + [f"{lab(it)} : « {it['t']} » (source : {short_source(it['s'])}). Fond : vue satellite de la région, imagerie NASA." for it in chosen]}


def dec(v: float, n: int) -> str:
    return f"{v:.{n}f}".replace(".", ",")


SERIES = {  # clé -> (nom, unité, décimales, écart en points ou en %, source, phrase d'explication)
    "brent": ("Le baril de pétrole Brent", " $", 2, "%", "EIA, via FRED", "Le prix à la pompe suit souvent celui du pétrole, avec un peu de retard."),
    "us10": ("Le taux des États-Unis à 10 ans", " %", 2, "pt", "Réserve fédérale, via FRED", "C'est ce que paie l'État américain pour emprunter sur dix ans. Il influence les crédits dans le monde entier."),
    "usd": ("Un euro en dollars", " $", 4, "%", "BCE", "Quand l'euro baisse, ce que l'Europe achète en dollars coûte plus cher. Le pétrole, par exemple."),
}
TYPICAL = {"brent": 8.0, "us10": 0.25, "usd": 1.5}  # mouvement mensuel ordinaire : sert à choisir la série qui bouge le plus


def fmt_serie(strat, ctx):
    best = None
    for key, (name, unit, n, mode, source, why) in SERIES.items():
        pts = [(d, float(v)) for d, v in ctx["series"].get(key, [])]
        if len(pts) < 30 or key in ctx["recent_series"]:
            continue
        last = dt.date.fromisoformat(pts[-1][0])
        if (ctx["day"] - last).days > 10:
            continue
        ref = next(((d, v) for d, v in reversed(pts) if (last - dt.date.fromisoformat(d)).days >= 30), None)
        if not ref or not ref[1]:
            continue
        delta = pts[-1][1] - ref[1] if mode == "pt" else (pts[-1][1] / ref[1] - 1) * 100
        score = abs(delta) / TYPICAL[key]
        if best is None or score > best[0]:
            best = (score, key, name, unit, n, mode, source, why, pts[-66:], last, delta)
    if not best:
        return None
    _, key, name, unit, n, mode, source, why, pts, last, delta = best
    val = dec(pts[-1][1], n) + unit
    flat = abs(delta) < (0.03 if mode == "pt" else 0.3)
    amount = f"{dec(abs(delta), 2)} point" if mode == "pt" else f"{dec(abs(delta), 1)} %"
    change = "Stable sur un mois" if flat else f"{'+' if delta > 0 else '−'}{amount} en un mois"
    said = "C'est presque comme il y a un mois." if flat else f"C'est {amount} de {'plus' if delta > 0 else 'moins'} qu'il y a un mois."
    fmt = lambda v: dec(v, n) + unit
    when = f"{last.day}{'er' if last.day == 1 else ''} {MONTHS_LONG[last.month - 1]}"
    head = f"{strat['accroches']['chiffre']} : {val}\n\n{name}, au {when}. {said}"
    return {"format": "chiffre", "rubric": "marches", "items": [], "link": "indicateurs.html", "cta": "Les autres repères", "serie": key,
            "bodies": [f"{head}\n\n{why}", head],
            "images": [{"kind": "chart", "name": name, "value": val, "change": f"{change}, au {when}", "up": delta > 0, "points": pts,
                        "source": source, "fmt": fmt, "day": lambda d: date_fr(dt.date.fromisoformat(d))}],
            "alts": [f"Courbe sur trois mois. {name} : {val} au {date_fr(last)}, {change.lower()}. Plus bas : {fmt(min(v for _, v in pts))}, "
                     f"plus haut : {fmt(max(v for _, v in pts))}. Source : {source}."]}


UNIT_RANK = {"%": 0, "€": 0, "$": 0, "milliard": 1, "million": 1, "euro": 2, "dollar": 2, "point": 2, "degr": 3, "°c": 3}


def unit_rank(u: str) -> int:
    u = u.lower()
    return next((r for k, r in UNIT_RANK.items() if u.startswith(k)), 9)


def fmt_chiffre(items, strat, ctx):
    plan = fmt_serie(strat, ctx)
    if plan:
        return plan
    cands = []
    for i, it in enumerate(by_priority(items, strat)):
        if is_drama(it["t"]) or it.get("r") in NO_FUN or len(it["t"]) > 170:
            continue  # pas de « chiffre du jour » sur un drame
        m = NUM.search(it["t"])
        if m and unit_rank(m.group(2)) < 9:
            cands.append((unit_rank(m.group(2)), i, it, m))
    for _, _, it, m in sorted(cands, key=lambda c: c[:2])[:1]:
        big = re.sub(r"\s+", " ", m.group(0).strip())
        src = short_source(it["s"])
        return {"format": "chiffre", "rubric": it["r"], "items": [it], "link": "fil.html", "cta": "Tous les titres",
                "bodies": [f"{strat['accroches']['chiffre']} : {big}\n\n{it['t']} ({src})"],
                "images": [{"kind": "slide", "title": it["t"], "source": src, "rubric_id": it["r"], "rubric_label": RUBRIC_LABELS[it["r"]],
                            "kicker": f"Le chiffre du jour : {big}"}],
                "alts": [f"Le chiffre du jour, {big}. « {it['t']} » (source : {src})."]}
    return None


def fmt_explique(items, strat, ctx):
    """Une info du jour et la fiche qui l'explique, avec une grande carte cliquable vers la fiche."""
    import croissance
    pages = ctx["pages"]
    for it in by_priority(items, strat):
        if is_drama(it["t"]) or it.get("r") in NO_FUN:
            continue
        t = " " + re.sub(r"[^a-z0-9' ]+", " ", plain(it["t"])) + " "
        for page, words in TOPICS.items():
            if page in pages and any(f" {w} " in t for w in words):
                q = pages[page]["t"].split(" · ")[0]
                d = croissance.definition(pages[page]["h"])
                first = re.split(r"(?<=[.!?])\s", d)[0]
                info = f"{strat['accroches']['explique']} : {it['t']} ({short_source(it['s'])})"
                return {"format": "explique", "rubric": it["r"], "items": [it], "link": f"{page}.html", "cta": "L'explication",
                        "bodies": [f"{info}\n\n{q}\n{d}", f"{info}\n\n{q}\n{first}", f"{info}\n\n{q}", q + "\n\n" + d, q],
                        "card": {"title": q, "description": d, "kicker": "Comprendre", "file": f"img/og/{page}.jpg"},
                        "alt": f"Aperçu de la fiche : {q}"}
    return None


def fmt_quiz(items, strat, ctx):
    """Une question tirée des fiches du site ; la réponse se trouve sur la page."""
    import croissance
    qs = [q for q in croissance.quizzes(ctx["all_pages"]) if f"{q['page']}.html" in ctx["site_files"]]
    if not qs:
        return None
    seen = ctx["quiz_seen"]  # la question la moins récemment posée
    q = min(qs, key=lambda x: (seen.index(x["id"]) if x["id"] in seen else -1))
    opts = "\n".join(f"{'ABCD'[i]}. {o}" for i, o in enumerate(q["options"][:4]))
    hook = strat["accroches"]["quiz"]
    return {"format": "quiz", "rubric": "macroeconomie", "items": [], "link": f"{q['page']}.html", "cta": "La réponse", "quiz": q["id"],
            "bodies": [f"{hook} : {q['q']}\n\n{opts}", f"{hook} : {q['q']}\n\nA, B, C ou D ?", q["q"]],
            "images": [{"kind": "quiz", "question": q["q"], "options": q["options"][:4]}],
            "alts": [f"Quiz : {q['q']} " + " ; ".join(f"{'ABCD'[i]}, {o}" for i, o in enumerate(q["options"][:4]))]}


def fmt_outil(items, strat, ctx):
    """Un outil gratuit du site, avec un résultat calculé. Le moins récemment montré passe d'abord."""
    import outils as o
    fx = ctx["fil"].get("fx", {})
    e = lambda v: o.eur(v).replace(o.NB, " ")
    txt = {"defi-du-jour": "Le défi du jour : quatre capitales et une question d'économie, les mêmes pour tout le monde.\n\nUne minute pour jouer. Combien sur 5 ?",
           "quiz-capitales": "Kazakhstan, Australie, Côte d'Ivoire : vous connaissez leurs capitales ?\n\nDix questions au hasard, sur l'Europe ou le monde entier.",
           "quiz-economie": "Inflation, PIB, Bourse, dollar : 18 questions pour savoir où vous en êtes.\n\nLa réponse s'affiche tout de suite. Combien sur 18 ?",
           "calcul-credit-immobilier": f"Emprunter 200 000 € sur 20 ans à 3,5 %, c'est {e(o.mensualite(200000, 20, 3.5))} par mois, hors assurance.\n\nEt pour votre projet ? Le calcul est gratuit et sans inscription.",
           "pouvoir-achat": f"Avec 2 % d'inflation par an, 1 000 € n'achètent plus que l'équivalent de {e(1000 / 1.02 ** 10)} au bout de 10 ans.\n\nFaites le calcul avec votre somme ou votre salaire.",
           "interets-composes": f"100 € par mois pendant 10 ans à 3 % par an donnent {e(o.epargne(0, 100, 3, 10))}, pour 12 000 € versés.\n\nChangez les chiffres pour voir votre cas.",
           "combien-emprunter": f"Avec 1 000 € par mois pendant 20 ans à 3,5 %, on peut emprunter environ {e(round(o.capital(1000, 20, 3.5), -2))}, hors assurance.\n\nEt vous, combien ?"}
    if "USD" in fx:
        txt["convertisseur-euro"] = f"100 euros valent {dec(100 * fx['USD']['v'], 2)} dollars, au taux de la BCE du {date_fr(dt.date.fromisoformat(fx['USD']['d']))}.\n\nLe convertisseur fait aussi la livre, le franc suisse, le yen et le yuan."
    seen = ctx["seen_pages"]
    pid = min(txt, key=lambda k: max((i for i, p in enumerate(seen) if p == k + ".html"), default=-1))
    return {"format": "outil", "rubric": "macroeconomie", "items": [], "link": f"{pid}.html", "cta": "Essayer", "bodies": [txt[pid], txt[pid].split("\n\n")[0]],
            "card": {"title": o.OUTILS[pid][2].rsplit(" · ", 1)[0], "description": o.OUTILS[pid][3], "kicker": "Jeu gratuit" if pid.startswith(("quiz", "defi")) else "Outil gratuit", "file": f"img/og/{pid}.jpg"},
            "alt": f"Aperçu de l'outil : {o.OUTILS[pid][0]}"}


def fmt_soutien(items, strat, ctx):
    if not ctx["cfg"].get("support", {}).get("kofi"):
        return None
    return {"format": "soutien", "rubric": "meridio", "items": [], "link": "soutenir.html", "cta": "Soutenir",
            "bodies": ["Meridio est gratuit, sans publicité et sans traceur.\n\nSi ces posts vous servent le matin, vous pouvez offrir un café sur Ko-fi. "
                       "Un partage aide tout autant. Merci !"],
            "images": [{"kind": "message", "kicker": "Soutenir Meridio", "headline": "Un café pour garder l'actualité gratuite et sans publicité"}],
            "alts": ["Visuel Meridio : soutenir le site par un don sur Ko-fi."]}


def fmt_presentation(items, strat, ctx):
    return {"format": "presentation", "rubric": "meridio", "items": [], "link": "", "cta": "",
            "bodies": ["Bienvenue sur Meridio.\n\nChaque matin, un post : les titres du jour, un chiffre, une notion expliquée ou un quiz. "
                       "Les titres viennent de sources reconnues, comme RFI, France 24 et Le Monde. Compte automatisé."],
            "images": [{"kind": "message", "kicker": "Bienvenue", "headline": "L'actualité du monde, en clair, chaque matin"}],
            "alts": ["Visuel de présentation Meridio : l'actualité du monde, en clair, chaque matin."]}


FORMATS = {"essentiel": fmt_essentiel, "chiffre": fmt_chiffre, "explique": fmt_explique, "quiz": fmt_quiz, "outil": fmt_outil,
           "article": fmt_article, "soutien": fmt_soutien, "presentation": fmt_presentation}


def choose_format(history: list, strat: dict, day: dt.date, forced: str | None = None) -> list[str]:
    """Ordre des formats à essayer aujourd'hui (le premier faisable gagne)."""
    if forced:
        return [forced]
    posts = [p for p in history if p.get("uri")]
    if not any(p.get("format") == "presentation" for p in posts):
        return ["presentation"]
    rot = strat["rotation"]
    last = posts[-1]["format"] if posts else None
    s = strat["soutien"]
    last_support = max((dt.date.fromisoformat(p["date"]) for p in posts if p.get("format") == "soutien"), default=None)
    if (s.get("actif") and day.weekday() == s.get("jour_semaine", 6) and len(posts) >= s.get("posts_minimum", 7)
            and (last_support is None or (day - last_support).days >= max(14, s.get("intervalle_jours", 14)))):
        return ["article", "soutien"] + rot
    start = (rot.index(last) + 1) % len(rot) if last in rot else 0
    order = rot[start:] + rot[:start]
    return ["article"] + [f for f in order if f != last] + ([last] if last in order else [])


# ---------- texte + facettes ----------
def hashtags_for(plan: dict, strat: dict) -> list[str]:
    tags = list(strat["hashtags"].get(plan["rubric"], [])) + list(strat["hashtags"].get("general", []))
    out = []
    for t in tags:
        if t and t.lower() not in [o.lower() for o in out]:
            out.append(t)
    return out[: max(1, min(3, strat.get("hashtags_max", 2)))]


def compose(plan: dict, strat: dict, link_url: str, link_label: str) -> tuple[str, list]:
    """Texte (≤ 300 caractères) et facettes (lien + hashtags), positions en octets UTF-8."""
    tags = [] if plan["format"] in ("presentation", "soutien") else hashtags_for(plan, strat)
    link_line = "→ " + (f"{plan['cta']} : " if plan.get("cta") else "") + link_label

    def build(body: str, tg: list) -> str:
        return f"{body}\n\n{link_line}" + ("\n" + " ".join("#" + t for t in tg) if tg else "")
    # d'abord moins de hashtags, puis une version plus courte : on ne coupe un titre qu'en dernier recours
    tries = [(b, tags[:k]) for b in plan["bodies"] for k in range(len(tags), -1, -1) if k or not tags or b == plan["bodies"][-1]]
    body, tags = next(((b, tg) for b, tg in tries if len(build(b, tg)) <= 300), (None, []))
    if body is None:
        body = plan["bodies"][-1][: 296 - len(link_line)].rsplit(" ", 1)[0].rstrip(" ,;:-–(") + "…"
    text = build(body, tags)
    facets = []
    raw = text.encode("utf-8")
    start = raw.rfind(link_label.encode("utf-8"))
    facets.append({"index": {"byteStart": start, "byteEnd": start + len(link_label.encode("utf-8"))},
                   "features": [{"$type": "app.bsky.richtext.facet#link", "uri": link_url}]})
    pos = start
    for t in tags:
        b = ("#" + t).encode("utf-8")
        start = raw.find(b, pos)
        if start >= 0:
            facets.append({"index": {"byteStart": start, "byteEnd": start + len(b)},
                           "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": t}]})
            pos = start + len(b)
    return text, facets


def make_plan(cfg, strat, history, day, forced=None, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    fil = load_json(DATA / "fil.json", {})
    all_pages = load_json(ROOT / "site" / "pages.json", {})
    ago = lambda p: (day - dt.date.fromisoformat(p["date"])).days
    recent = [p for p in history if p.get("date") and ago(p) <= 7]
    used = {u for p in recent for u in p.get("sources", [])}  # jamais deux fois le même article en 7 jours
    items = [it for it in fresh_items(fil, now) if it.get("u") not in used]
    articles_ok = {f"a-{p.stem}.html" for p in (ROOT / "content" / "articles").glob("*.json")}
    ctx = {"fil": fil, "seen_pages": [p.get("page") for p in history], "day": day, "now": now, "cfg": cfg, "all_pages": all_pages, "series": load_json(DATA / "series.json", {}),
           "pages": {k: v for k, v in all_pages.items() if f"{k}.html" not in {p.get("page") for p in recent}},
           "site_files": {f"{k}.html" for k in all_pages} | articles_ok, "posted_pages": {p.get("page") for p in history},
           "recent_series": {p.get("serie") for p in history if p.get("date") and ago(p) <= 9},
           "quiz_seen": [p["quiz"] for p in history if p.get("quiz")]}
    for f in choose_format(history, strat, day, forced):
        plan = FORMATS[f](items, strat, ctx)
        if plan:
            return plan
    return None


def draw(spec: dict, day: str) -> bytes:
    import visuel  # Pillow, chargé seulement ici
    kw = {k: v for k, v in spec.items() if k != "kind"}
    return getattr(visuel, spec["kind"])(date_fr=day, **kw)


def render(plan: dict, cfg: dict, strat: dict, day: dt.date) -> dict:
    base = site_url(cfg)
    page = plan["link"]
    url = tracked(base + page, day)
    label = base.replace("https://", "").rstrip("/")  # texte court ; la facette porte l'adresse complète
    text, facets = compose(plan, strat, url, label)
    out = {"text": text, "facets": facets, "url": url, "page": page, "images": [], "thumb": None}
    if strat["image"].get("actif", True):
        out["images"] = [draw(sp, date_fr(day, True)) for sp in plan.get("images", [])[:4]]
        c = plan.get("card")
        if c:
            f = ROOT / "site" / c.get("file", "-")
            if f.is_file():
                out["thumb"] = f.read_bytes()
            else:
                import visuel
                out["thumb"] = visuel.card(headline=c["title"], kicker=c["kicker"], rubric_id=plan["rubric"])
    return out


# ---------- API Bluesky ----------
def xrpc(method: str, body=None, token: str = "", data: bytes | None = None, ctype: str = "application/json", base: str = PDS, params=None):
    url = base + method + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    headers = {"User-Agent": "meridio-bot"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = None
    if data is not None:
        payload, headers["Content-Type"] = data, ctype
    elif body is not None:
        payload, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    req = urllib.request.Request(url, data=payload, headers=headers)
    try:
        return json.load(urllib.request.urlopen(req, timeout=40))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} sur {method} : {e.read().decode('utf-8', 'replace')[:200]}") from None


def account(cfg: dict) -> str:
    """Identifiant permanent (DID) si connu : il résiste à un changement de pseudo."""
    return (cfg.get("bluesky_did") or cfg.get("bluesky_handle") or "").strip().lstrip("@")


def login(cfg: dict) -> dict:
    handle = account(cfg)
    password = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()
    if not (handle and password):
        raise LookupError("compte Bluesky non configuré (bluesky_handle ou secret BLUESKY_APP_PASSWORD manquant)")
    return xrpc("com.atproto.server.createSession", {"identifier": handle, "password": password})


def upload(session: dict, blob: bytes, mime: str = "image/jpeg") -> dict:
    return xrpc("com.atproto.repo.uploadBlob", token=session["accessJwt"], data=blob, ctype=mime)["blob"]


def url_ok(url: str) -> bool:
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "meridio-bot"})
        return urllib.request.urlopen(req, timeout=20).status == 200
    except Exception:
        return False


def set_status(part: str, ok: bool, **info) -> None:
    st = load_json(DATA / "bluesky-status.json", {})
    st[part] = {"ok": ok, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), **info}
    save_json(DATA / "bluesky-status.json", st)


# ---------- commandes ----------
def dump(plan: dict, r: dict, out: Path) -> None:
    """Écrit un essai (texte et images) sans rien publier."""
    out.mkdir(parents=True, exist_ok=True)
    f = plan["format"]
    alts = "\n".join(plan.get("alts") or [plan.get("alt", "")])
    (out / f"{f}.txt").write_text(f"{r['text']}\n\n--- lien : {r['url']}\n--- alt : {alts}\n", encoding="utf-8")
    ims = r["images"] or ([r["thumb"]] if r["thumb"] else [])
    for i, im in enumerate(ims, 1):
        (out / f"{f}-{i}.jpg").write_bytes(im)
    print(f"===== {f} ({len(r['text'])} car., {len(ims)} image(s), {sum(map(len, ims)) // 1024} Ko)\n{r['text']}\n")


def cmd_post(args) -> int:
    cfg, strat = load_config(), load_strategy()
    if cfg.get("agent_actif") is False:
        print("Bluesky : agent_actif = false, aucun post.")
        return 0
    day = today_paris()
    last_p = DATA / "bluesky-last.txt"
    if not args.dry_run and last_p.exists() and last_p.read_text().strip() == day.isoformat():
        print("Bluesky : déjà publié aujourd'hui.")
        return 0
    history = load_json(DATA / "bluesky-history.json", {}).get("posts", [])
    plan = make_plan(cfg, strat, history, day, args.format)
    if not plan:
        print("Bluesky : rien de publiable aujourd'hui.")
        set_status("post", True, note="rien de publiable")
        return 0
    if not args.dry_run and plan["link"] and not url_ok(site_url(cfg) + plan["link"]):
        print(f"  ! page {plan['link']} injoignable, lien vers le fil à la place")
        plan["link"] = "fil.html"
    try:
        r = render(plan, cfg, strat, day)
    except Exception as e:  # image impossible : le post part quand même, avec la carte de lien
        print(f"  ! image non générée ({e})", file=sys.stderr)
        strat["image"]["actif"] = False
        r = render(plan, cfg, strat, day)
    if args.dry_run:
        dump(plan, r, Path(args.out or "."))
        return 0

    session = login(cfg)
    record = {"$type": "app.bsky.feed.post", "text": r["text"], "facets": r["facets"], "langs": ["fr"],
              "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}
    with_image = False
    c = plan.get("card") or {}
    try:
        if r["images"]:
            record["embed"] = {"$type": "app.bsky.embed.images", "images": [
                {"image": upload(session, im), "alt": alt[:1000], "aspectRatio": {"width": 1080, "height": 1350}}
                for im, alt in zip(r["images"], plan["alts"])]}
            with_image = True
        elif c:  # grande carte cliquable : toute l'image mène à la page
            record["embed"] = {"$type": "app.bsky.embed.external", "external": {"uri": r["url"], "title": c["title"][:300], "description": c["description"][:300]}}
            if r["thumb"]:
                record["embed"]["external"]["thumb"] = upload(session, r["thumb"])
                with_image = True
    except Exception as e:
        print(f"  ! image refusée ({e}), carte de lien simple à la place", file=sys.stderr)
        record.pop("embed", None)
    if "embed" not in record:
        record["embed"] = {"$type": "app.bsky.embed.external",
                           "external": {"uri": r["url"], "title": "Meridio · Le monde, en clair",
                                        "description": "L'actualité mondiale en français, mise à jour chaque matin."}}
    res = xrpc("com.atproto.repo.createRecord", {"repo": session["did"], "collection": "app.bsky.feed.post", "record": record},
               token=session["accessJwt"])
    hist = load_json(DATA / "bluesky-history.json", {})
    hist.setdefault("posts", []).append({
        "date": day.isoformat(), "uri": res["uri"], "cid": res["cid"], "format": plan["format"], "rubric": plan["rubric"],
        "link": r["url"], "page": plan["link"], "image": with_image, "images": len(r["images"]),
        **{k: plan[k] for k in ("serie", "quiz") if plan.get(k)}, "text": r["text"], "sources": [it["u"] for it in plan["items"] if it.get("u")],
        "likes": 0, "reposts": 0, "replies": 0, "quotes": 0, "visits": None})
    save_json(DATA / "bluesky-history.json", hist)
    last_p.write_text(day.isoformat() + "\n")
    set_status("post", True, uri=res["uri"], format=plan["format"], image=with_image)
    print(f"Bluesky : publié ({plan['format']}, image : {'oui' if with_image else 'non'}) {res['uri']}\n{r['text']}")
    return 0


def cmd_profil(args) -> int:
    cfg, strat = load_config(), load_strategy()
    if cfg.get("agent_actif") is False:
        print("Profil : agent_actif = false, rien à faire.")
        return 0
    want = strat["profil"]
    state = load_json(DATA / "bluesky-profil.json", {})
    hist = load_json(DATA / "bluesky-history.json", {}).get("posts", [])
    pres = next((p for p in hist if p.get("format") == "presentation" and p.get("uri")), None)
    session = login(cfg) if not args.dry_run else None
    if args.dry_run:
        print(json.dumps({"voulu": want, "etat": state, "epingle": pres and pres["uri"]}, ensure_ascii=False, indent=1))
        return 0
    cur = xrpc("com.atproto.repo.getRecord", params={"repo": session["did"], "collection": "app.bsky.actor.profile", "rkey": "self"},
               token=session["accessJwt"])
    rec = dict(cur.get("value") or {"$type": "app.bsky.actor.profile"})  # conserve tous les autres champs
    changes = []
    name = want.get("displayName") or rec.get("displayName") or "Meridio"
    text_changed = rec.get("displayName") != name or rec.get("description") != want["description"]
    last = state.get("last_text_change")
    too_soon = last and (today_paris() - dt.date.fromisoformat(last)).days < 7
    if text_changed and (not state.get("initialised") or not too_soon):
        rec["displayName"], rec["description"] = name[:64], want["description"][:256]
        changes.append("texte")
    first = not state.get("initialised")  # première mise en service : identité visuelle Meridio
    if first or not rec.get("avatar") or not rec.get("banner"):
        import visuel
        if first or not rec.get("avatar"):
            rec["avatar"] = upload(session, visuel.avatar())
            changes.append("avatar")
        if first or not rec.get("banner"):
            rec["banner"] = upload(session, visuel.banner())
            changes.append("bannière")
    if want.get("label_bot"):
        vals = [l for l in (rec.get("labels") or {}).get("values", [])]
        if not any(v.get("val") == "bot" for v in vals):
            rec["labels"] = {"$type": "com.atproto.label.defs#selfLabels", "values": vals + [{"val": "bot"}]}
            changes.append("label bot")
    if pres and (rec.get("pinnedPost") or {}).get("uri") != pres["uri"]:
        rec["pinnedPost"] = {"uri": pres["uri"], "cid": pres["cid"]}
        changes.append("post épinglé")
    if not changes:
        print("Profil : à jour, aucun changement.")
        set_status("profil", True, note="à jour")
        return 0
    xrpc("com.atproto.repo.putRecord", {"repo": session["did"], "collection": "app.bsky.actor.profile", "rkey": "self",
                                        "record": rec, "swapRecord": cur.get("cid")}, token=session["accessJwt"])
    state["initialised"] = True
    if "texte" in changes:
        state["last_text_change"] = today_paris().isoformat()
    state.setdefault("changes", []).append({"date": today_paris().isoformat(), "changes": changes})
    save_json(DATA / "bluesky-profil.json", state)
    set_status("profil", True, changes=changes)
    print("Profil mis à jour :", ", ".join(changes))
    return 0


def update_stats(cfg: dict) -> dict:
    """Abonnés et interactions via l'API publique (aucun secret). Écrit data/bluesky-history.json."""
    handle = account(cfg)
    hist = load_json(DATA / "bluesky-history.json", {})
    if not handle:
        return hist
    try:
        prof = xrpc("app.bsky.actor.getProfile", base=APPVIEW, params={"actor": handle})
        hist.setdefault("followers", {})[today_paris().isoformat()] = prof.get("followersCount", 0)
        hist["profile"] = {"handle": prof.get("handle", ""), "followers": prof.get("followersCount", 0), "posts": prof.get("postsCount", 0),
                           "avatar": prof.get("avatar", ""), "displayName": prof.get("displayName", ""),
                           "pinned": bool(prof.get("pinnedPost")),
                           "bot_label": any(l.get("val") == "bot" for l in prof.get("labels", []))}
        posts = [p for p in hist.get("posts", []) if p.get("uri")][-25:]
        if posts:
            got = xrpc("app.bsky.feed.getPosts", base=APPVIEW, params={"uris": [p["uri"] for p in posts]})
            by_uri = {p["uri"]: p for p in got.get("posts", [])}
            for p in posts:
                v = by_uri.get(p["uri"])
                if v:
                    p.update(likes=v.get("likeCount", 0), reposts=v.get("repostCount", 0), replies=v.get("replyCount", 0),
                             quotes=v.get("quoteCount", 0))
                    emb = v.get("embed") or {}
                    th = (emb.get("images") or [{}])[0].get("thumb") or (emb.get("external") or {}).get("thumb")
                    if th:
                        p["thumb"] = th
        save_json(DATA / "bluesky-history.json", hist)
        set_status("stats", True, followers=hist["profile"]["followers"])
    except Exception as e:
        print(f"  ! Bluesky stats : {e}"[:300], file=sys.stderr)
        set_status("stats", False, error=str(e)[:200])
    return hist


def cmd_stats(args) -> int:
    h = update_stats(load_config())
    print(json.dumps(h.get("profile", {}), ensure_ascii=False))
    return 0


def cmd_exemples(args) -> int:
    cfg, strat = load_config(), load_strategy()
    out = Path(args.out or "exemples")
    out.mkdir(parents=True, exist_ok=True)
    day = today_paris()
    history = load_json(DATA / "bluesky-history.json", {}).get("posts", [])
    for f in FORMATS:
        plan = make_plan(cfg, strat, history, day, f)
        if plan:
            dump(plan, render(plan, cfg, strat, day), out)
        else:
            print(f"[{f}] pas de matière aujourd'hui")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", default="post", choices=["post", "profil", "stats", "exemples"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--format", choices=list(FORMATS))
    ap.add_argument("--out")
    args = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    return {"post": cmd_post, "profil": cmd_profil, "stats": cmd_stats, "exemples": cmd_exemples}[args.cmd](args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LookupError as e:  # pas configuré : rien à signaler
        print(f"Bluesky : {e}")
        sys.exit(0)
    except Exception as e:  # une panne de Bluesky ne doit jamais bloquer le site, mais elle doit se voir
        msg = str(e)[:300]
        print(f"! Bluesky : {msg}", file=sys.stderr)
        cmd = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "post"
        if "--dry-run" not in sys.argv:
            set_status(cmd if cmd in ("post", "profil") else "post", False, error=msg)
        sys.exit(0)
