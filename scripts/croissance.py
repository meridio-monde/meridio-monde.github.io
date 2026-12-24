"""Visibilité et revenus : titres et descriptions pour Google, liens internes lisibles par les robots,
quiz corrigés, partage et soutien. Appliqué à toutes les pages en fin de construction (build.py).

Règles : aucun traceur, aucun service payant, jamais d'appel au don sur un sujet Géopolitique ou Société.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from html import escape

SITE_NAME = "Meridio"
# page -> (titre Google, description Google). Rien qui ne soit vraiment dans la page.
SEO = {
    "une": ("Actualité internationale et économie, expliquées simplement · Meridio",
            "Les grands titres du jour dans le monde, choisis chaque matin, et des fiches claires pour comprendre l'économie. Gratuit, sans publicité."),
    "fil": ("L'actualité du monde aujourd'hui, titre par titre · Meridio",
            "Tous les titres des 36 dernières heures, classés par rubrique, avec le lien vers l'article d'origine. Mis à jour chaque matin."),
    "geopolitique": ("Géopolitique : l'actualité internationale du jour · Meridio",
                     "Conflits, diplomatie, sommets : les derniers titres de géopolitique et des dossiers datés, avec leurs sources."),
    "macroeconomie": ("Économie mondiale : croissance, inflation, taux · Meridio",
                      "Croissance, inflation et taux directeurs par pays, avec les derniers titres et des dossiers pour comprendre ce que cela change pour vous."),
    "marches": ("Marchés et finance : l'actualité du jour · Meridio",
                "Bourse, taux, pétrole, épargne : les derniers titres et les repères chiffrés, avec leur date et leur source."),
    "entreprises": ("Entreprises : l'actualité économique du jour · Meridio",
                    "Industrie, résultats, emploi : les derniers titres sur les entreprises, avec des dossiers et leurs sources."),
    "technologie": ("Technologie et IA : l'actualité du jour · Meridio",
                    "Intelligence artificielle, numérique, jeux vidéo : les derniers titres et des dossiers expliqués simplement."),
    "energie-climat": ("Énergie et climat : l'actualité du jour · Meridio",
                       "Pétrole, électricité, climat : les derniers titres et des dossiers pour comprendre les prix et les décisions."),
    "societe": ("Société : l'actualité du jour dans le monde · Meridio",
                "Les derniers titres de société dans le monde, avec le lien vers chaque article d'origine."),
    "sciences": ("Sciences et espace : l'actualité du jour · Meridio",
                 "Espace, découvertes, recherche : les derniers titres de sciences et des dossiers clairs, avec leurs sources."),
    "indicateurs": ("Taux de la BCE, de la Fed, euro/dollar, pétrole : les chiffres clés · Meridio",
                    "Taux directeurs, taux de change, Brent, inflation et croissance, avec la date et la source de chaque chiffre."),
    "comprendre": ("Comprendre l'économie : 11 fiches simples et gratuites · Meridio",
                   "Inflation, PIB, dette, Bourse, banque centrale : une définition simple, un exemple concret et un quiz pour vérifier."),
    "dictionnaire": ("Dictionnaire de l'économie et de la géopolitique · Meridio",
                     "Les mots de l'actualité définis en une ou deux phrases : économie, finance, énergie, institutions."),
    "institutions": ("FMI, BCE, ONU, OMC : à quoi servent les grandes institutions ? · Meridio",
                     "Le rôle des grandes institutions internationales, expliqué simplement."),
    "comprendre-pib": ("PIB : définition simple, calcul et exemple · Meridio", None),
    "comprendre-banque-centrale": ("Banque centrale : rôle et fonctionnement, expliqués simplement · Meridio", None),
    "comprendre-taux-interet": ("Taux d'intérêt : effets sur l'économie et simulateur de crédit · Meridio",
                                "Pourquoi une hausse des taux ralentit l'économie, expliqué simplement. Avec un simulateur : mensualité et coût total de votre crédit."),
    "comprendre-dette-publique": ("Dette publique : définition simple, et pourquoi les États s'endettent · Meridio", None),
    "comprendre-inflation": ("Inflation : définition simple, causes et exemple · Meridio", None),
    "comprendre-dollar": ("Pourquoi le dollar domine-t-il le monde ? Explication simple · Meridio", None),
    "comprendre-bourse": ("Comment fonctionne la Bourse ? Explication simple · Meridio", None),
    "comprendre-recession": ("Récession : définition simple et conséquences · Meridio", None),
    "comprendre-union-europeenne": ("Comment fonctionne l'Union européenne ? Explication simple · Meridio", None),
    "comprendre-mondialisation": ("Mondialisation : définition simple et exemples · Meridio", None),
    "comprendre-commerce-international": ("Commerce international : définition simple et fonctionnement · Meridio", None),
}
# bonne réponse de chaque question de quiz (rang du bouton, à partir de 0)
QUIZ = {
    "comprendre-pib": [1, 1], "comprendre-banque-centrale": [1, 1], "comprendre-taux-interet": [1], "comprendre-dette-publique": [1],
    "comprendre-inflation": [1, 2], "comprendre-dollar": [1, 1], "comprendre-bourse": [1, 1], "comprendre-recession": [1],
    "comprendre-union-europeenne": [2, 1], "comprendre-mondialisation": [2], "comprendre-commerce-international": [1, 1],
}
NO_DON = ("geopolitique", "societe")
NO_DON_PAGES = ("a-ormuz-petrole", "a-analyse-petrole")  # sujets liés à un conflit, classés en Énergie


def esc(s) -> str:
    return escape(str(s), quote=True)


def _text(h: str) -> str:
    import html
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def definition(h: str) -> str:
    """Première définition d'une fiche « Comprendre »."""
    m = re.search(r'id="etape-1".*?<p class="font-display[^>]*>(.*?)</p>', h, re.S)
    return _text(m.group(1)) if m else ""


def quizzes(pages: dict) -> list[dict]:
    out = []
    for pid, answers in QUIZ.items():
        sets = re.findall(r"<fieldset.*?</fieldset>", pages.get(pid, {}).get("h", ""), re.S)
        for n, (f, good) in enumerate(zip(sets, answers)):
            q = re.search(r'font-medium">(.*?)</p>', f, re.S)
            opts = [_text(o) for o in re.findall(r"<button[^>]*>(.*?)</button>", f, re.S)]
            if q and good < len(opts):
                out.append({"id": f"{pid}-{n + 1}", "page": pid, "q": _text(q.group(1)), "options": opts, "good": good})
    return out


def _quiz(pid: str, h: str) -> str:
    it = iter(QUIZ.get(pid, []))

    def one(m):
        good = next(it, None)
        if good is None:
            return m.group(0)
        f = m.group(0).replace("<fieldset ", f'<fieldset data-quiz="{good}" ', 1).replace("<button ", '<button type="button" ')
        return f.replace("</fieldset>", '<p aria-live="polite" class="qz" hidden></p></fieldset>')
    return re.sub(r"<fieldset .*?</fieldset>", one, h, flags=re.S)


def file_of(pid: str) -> str:
    return "./" if pid == "une" else f"{pid}.html"


def links(h: str, ids) -> str:
    """Liens « #page » -> « page.html » : les moteurs de recherche peuvent les suivre, l'application les ouvre sans recharger."""
    return re.sub(r'href="(?:\./)?#([a-z0-9-]+)"', lambda m: f'href="{file_of(m.group(1))}"' if m.group(1) in ids else m.group(0), h)


def rubric_of(h: str) -> str:
    m = re.search(r'href="#([a-z-]+)"[^>]*>Toute la rubrique', h) or re.search(r'class="rubtag" href="#([a-z-]+)"', h)
    return m.group(1) if m else ""


def share_box(pid: str, title: str, base: str, cfg: dict, don: bool) -> str:
    url = base + ("" if pid == "une" else f"{pid}.html")
    txt = urllib.parse.quote(f"{title} {url}")
    b = [f'<button class="btn" data-share="{esc(url)}" data-title="{esc(title)}" type="button">Partager</button>',
         f'<a class="btn" data-sh="whatsapp" href="https://wa.me/?text={txt}" rel="noopener" target="_blank">WhatsApp</a>',
         f'<a class="btn" data-sh="bluesky" href="https://bsky.app/intent/compose?text={txt}" rel="noopener" target="_blank">Bluesky</a>']
    who = cfg.get("bluesky_handle", "")
    follow = (f' Un résumé de l\'actualité chaque matin : <a href="https://bsky.app/profile/{esc(who)}" rel="noopener" target="_blank">suivez Meridio sur Bluesky</a>.'
              if who else "")
    out = (f'<section aria-label="Partager" class="wrap apres"><div class="part"><div><h2>Partager cette page</h2><p>Elle peut servir à quelqu\'un.{follow}</p></div>'
           f'<div class="btns">{"".join(b)}</div></div>')
    kofi = cfg.get("support", {}).get("kofi")
    if don and kofi:
        out += ('<div class="part don"><div><h2>Cette page vous a aidé ?</h2><p>Meridio est gratuit et sans publicité. Un café aide à le faire vivre.</p></div>'
                f'<div class="btns"><a class="btn kofi" href="{esc(kofi)}" rel="noopener" target="_blank">Offrir un café</a></div></div>')
    return out + "</section>"


def breadcrumb(pid: str, title: str, h_rubric: tuple | None, base: str) -> str:
    if not base or pid in ("une", "introuvable"):
        return ""
    trail = [("Accueil", base)]
    if pid.startswith("comprendre-"):
        trail.append(("Comprendre", base + "comprendre.html"))
    elif h_rubric == "outil":
        trail.append(("Outils", base + "outils.html"))
    elif h_rubric:
        trail.append((h_rubric[1], base + h_rubric[0] + ".html"))
    trail.append((title.rsplit(" · ", 1)[0], base + pid + ".html"))
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(trail)]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def apply(P: dict, cfg: dict, base: str, rubrics: dict) -> None:
    ids = set(P) - {"introuvable"}
    for pid, p in P.items():
        h, title = p["h"], p["t"].split(" · ")[0]
        rub = rubric_of(h) if pid.startswith("a-") else ""
        if rub in rubrics:
            p["rub"] = [rub, rubrics[rub][0]]
        if pid in QUIZ:
            h = _quiz(pid, h).replace(' style="opacity:0;transform:translateY(8px)"', "")  # schémas restés invisibles
        if pid.startswith(("a-", "comprendre-")) or p.get("outil"):
            don = pid.startswith("comprendre-") or (p.get("outil") and pid != "prix-petrole") or (rub in rubrics and rub not in NO_DON and pid not in NO_DON_PAGES)
            h += share_box(pid, title, base, cfg, don)
        if pid in SEO:
            p["t"], d = SEO[pid]
            p["d"] = d or definition(h)[:200]
        p["h"] = links(h, ids)
