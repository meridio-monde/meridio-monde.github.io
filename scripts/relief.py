"""Globe 3D en tête des pages. Un seul moteur (site/globe.js) ; ici, seulement ce qu'il montre sur chaque page."""
from __future__ import annotations

import html
import json
import re

V = {"Francfort": (50.1, 8.7), "Washington": (38.9, -77.0), "New York": (40.7, -74.0), "Londres": (51.5, -0.1), "Paris": (48.9, 2.4), "Berne": (46.9, 7.4), "Genève": (46.2, 6.1),
     "Tokyo": (35.7, 139.7), "Pékin": (39.9, 116.4), "Shanghai": (31.2, 121.5), "Taïwan": (25.0, 121.5), "Bruxelles": (50.8, 4.4), "New Delhi": (28.6, 77.2), "Brasilia": (-15.8, -47.9),
     "Le Cap": (-33.9, 18.4), "Singapour": (1.3, 103.8), "Los Angeles": (34.1, -118.2), "Rotterdam": (51.9, 4.5), "Sydney": (-33.9, 151.2), "Brent": (60.8, 1.7)}
CY, OR, VE, VI, RO = "#4fd8eb", "#f2c14e", "#6fd39a", "#b49cff", "#ff7a5c"
UE = "040 056 100 191 196 203 208 233 246 250 276 300 348 372 380 428 440 442 528 616 620 642 703 705 724 752".split()


def etat(noms: dict | list = (), arcs=(), c=CY, focus=(35, 15, 4.3), pays=()) -> dict:
    """noms : ville -> étiquette (vide : point seul) ; arcs : (ville, ville)."""
    noms = noms if isinstance(noms, dict) else {n: "" for n in noms}
    return {"pins": [{"lat": V[n][0], "lon": V[n][1], "c": c, "lead": True, "title": l or n, "k": ""} for n, l in noms.items()],
            "labels": [{"lat": V[n][0], "lon": V[n][1], "html": f"<span>{html.escape(l)}</span>"} for n, l in noms.items() if l],
            "arcs": [{"a": V[a], "b": V[b], "c": c, "k": 1} for a, b in arcs],
            "countries": [{"iso": i, "c": c} for i in pays], "focus": list(focus), "jour": focus[1]}


def etoile(centre: str, autres: list) -> list:
    return [(centre, x) for x in autres]


MONNAIES = {"Francfort": "Euro", "Washington": "Dollar", "Londres": "", "Tokyo": "Yen", "Pékin": "Yuan"}
BANQUES = {"Francfort": "BCE", "Washington": "Fed", "Londres": "", "Tokyo": "Banque du Japon"}
ROUTE = [("Shanghai", "Singapour"), ("Singapour", "Rotterdam"), ("Shanghai", "Los Angeles"), ("New York", "Rotterdam"), ("Brasilia", "Rotterdam")]
CARREFOURS = ["Paris", "New York", "Brasilia", "Le Cap", "New Delhi"]
ETATS = {
    "outils": etat(CARREFOURS, etoile("Paris", CARREFOURS[1:]), OR, (25, 5, 4.3)),
    "convertisseur-euro": etat({**MONNAIES, "Berne": ""}, etoile("Francfort", ["Washington", "Londres", "Tokyo", "Pékin"]), CY, (42, 0, 4.3)),
    "prix-petrole": etat({"Brent": "Pétrole Brent, mer du Nord"}, c=OR, focus=(48, 4, 4.3)),
    "calcul-credit-immobilier": etat({"Francfort": "BCE"}, etoile("Francfort", ["Paris", "Bruxelles"]), OR, (44, 8, 4.3)),
    "combien-emprunter": etat(["Paris"], c=VE, focus=(42, 3, 4.3)),
    "interets-composes": etat(["Paris", "Londres", "New York", "Tokyo"], [("Paris", "New York"), ("Londres", "Tokyo")], VE, (35, -30, 4.3)),
    "interets-livret-a": etat({"Paris": "Banque de France"}, etoile("Paris", ["Francfort"]), VE, (43, 4, 4.3)),
    "objectif-epargne": etat(["Paris", "New Delhi"], [("Paris", "New Delhi")], VE, (30, 35, 4.3)),
    "pouvoir-achat": etat(pays=UE, c=RO, focus=(44, 12, 4.3)),
    "calcul-pourcentage": etat(CARREFOURS, etoile("New York", ["Paris", "Brasilia"]), VI, (15, -40, 4.3)),
    "quiz-economie": etat(["New York", "Paris", "Tokyo", "Shanghai", "Brasilia"], [("New York", "Paris"), ("Paris", "Shanghai")], OR, (30, 40, 4.3)),
    "indicateurs": etat(BANQUES, c=CY, focus=(40, -25, 4.3)),
    "institutions": etat({"Francfort": "BCE", "Washington": "Fed, FMI", "New York": "", "Bruxelles": "", "Genève": ""}, c=CY, focus=(42, -32, 4.3)),
    "dictionnaire": etat(CARREFOURS, c=VI, focus=(15, 20, 4.3)),
    "comprendre": etat(CARREFOURS + ["Tokyo"], etoile("Paris", ["New York", "Tokyo", "Le Cap"]), CY, (25, 20, 4.3)),
    "comprendre-inflation": etat(pays=UE, c=RO, focus=(44, 12, 4.3)),
    "comprendre-pib": etat({"Washington": "États-Unis", "Pékin": "Chine", "Francfort": "Zone euro"}, c=OR, focus=(45, 40, 4.3)),
    "comprendre-recession": etat(["New York", "Londres", "Francfort", "Tokyo"], etoile("New York", ["Londres", "Francfort", "Tokyo"]), RO, (42, -45, 4.3)),
    "comprendre-banque-centrale": etat(BANQUES, c=CY, focus=(42, -25, 4.3)),
    "comprendre-taux-interet": etat({"Francfort": "BCE", "Washington": "Fed"}, [("Francfort", "Washington")], CY, (42, -32, 4.3)),
    "comprendre-dette-publique": etat(["Paris", "Washington", "Tokyo"], [("Paris", "Tokyo"), ("Paris", "Washington")], RO, (42, -15, 4.3)),
    "comprendre-bourse": etat({"Paris": "Paris", "New York": "New York", "Tokyo": "Tokyo", "Shanghai": "Shanghai"}, [("Paris", "New York"), ("Shanghai", "Tokyo")], VE, (38, -20, 4.3)),
    "comprendre-dollar": etat({"Washington": "Dollar"}, etoile("Washington", ["Francfort", "Pékin", "Brasilia", "Le Cap", "Tokyo"]), VE, (30, -60, 4.3)),
    "comprendre-commerce-international": etat(["Shanghai", "Singapour", "Rotterdam", "Los Angeles", "New York"], ROUTE, OR, (28, 60, 4.3)),
    "comprendre-mondialisation": etat({"Los Angeles": "Conçu", "Taïwan": "Puces", "Shanghai": "Assemblé", "Paris": "Vendu"}, [("Los Angeles", "Taïwan"), ("Taïwan", "Shanghai"), ("Shanghai", "Paris")], CY, (38, 75, 4.3)),
    "comprendre-union-europeenne": etat({"Bruxelles": "Bruxelles"}, pays=UE, c="#6f8cff", focus=(47, 12, 4.3)),
}
RUBRIQUES = {"marches": (38, -40, 4.3), "entreprises": (42, -10, 4.3), "technologie": (35, -100, 4.3), "societe": (40, 20, 4.3), "sciences": (35, 10, 4.3)}


def globe(state: dict, label="Globe terrestre en 3D") -> str:
    return (f'<div aria-label="{html.escape(label)}" class="gslot" data-state="{html.escape(json.dumps(state, ensure_ascii=False, separators=(",", ":")))}">'
            '<img alt="" class="poster" height="1100" src="img/globe-poster.jpg" width="1100"></div>')


def apply(P: dict) -> None:
    for pid, st in ETATS.items():
        if pid not in P or 'class="gslot"' in P[pid]["h"]:
            continue
        def deux(m, st=st):
            return f'{m.group(1)[:-2]} h3d"><div class="tx">{m.group(2)}</div>{globe(st)}{m.group(3)}'
        h, n = re.subn(r'(<div class="wrap pgh">)(.*?)(</div>)', deux, P[pid]["h"], count=1, flags=re.S)
        if not n:
            h, n = re.subn(r'(<header class="container-m[^"]*">)(.*?)(</header>)', deux, h, count=1, flags=re.S)
        if n:
            P[pid]["h"] = h
    m = re.search(r'class="gslot" data-state="([^"]*)"', P["une"]["h"])
    pins = json.loads(html.unescape(m.group(1)))["pins"] if m else []
    for pid, focus in RUBRIQUES.items():  # la photo de tête laisse la place au globe, avec les dossiers de la rubrique
        if pid not in P:
            continue
        h1 = re.search(r"<h1>(.*?)</h1>", P[pid]["h"], re.S)
        nom = html.unescape(h1.group(1)) if h1 else ""
        mine = [p for p in pins if p.get("k") == nom]
        f = [mine[0]["lat"] * .8, mine[0]["lon"], focus[2]] if mine else list(focus)
        def rh(m, st={"pins": mine, "focus": f, "jour": f[1]}):
            return f'<section class="rh g3"{m.group(1)}><div class="wrap in"><div>{m.group(2)}</div>{globe(st, "Globe des dossiers de la rubrique")}</div></section>'
        P[pid]["h"] = re.sub(r'<section class="rh"([^>]*)><div class="bg".*?</div><div class="wrap in">(.*?)</div></section>', rh, P[pid]["h"], count=1, flags=re.S)
