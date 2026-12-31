"""Outils gratuits : convertisseur, calculateurs, prix du pétrole et quiz.

Chaque page répond à une recherche précise. Les résultats de départ et les tableaux sont calculés ici,
donc lisibles sans JavaScript et par Google ; site/app.js (fonction `tools`) prend ensuite le relais.
Formules mathématiques et chiffres déjà collectés par le site (BCE, EIA via FRED), rien d'autre.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from html import escape

import capitales
import croissance
import relief

NB = "\u00a0"
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
NAMES = {"USD": ("dollar américain", "dollars"), "GBP": ("livre sterling", "livres"), "CHF": ("franc suisse", "francs suisses"),
         "JPY": ("yen japonais", "yens"), "CNY": ("yuan chinois", "yuans")}
# page -> (nom court, phrase, titre Google, description Google)
OUTILS = {
    "defi-du-jour": ("Défi du jour", "5 questions, les mêmes pour tout le monde. Nouveau chaque jour.",
                     "Défi du jour : 5 questions de culture générale, nouvelles chaque jour · Meridio",
                     "Chaque jour, 5 questions sur les capitales et l'économie, les mêmes pour tous. Une minute pour jouer, un score à partager. Gratuit, sans inscription."),
    "quiz-capitales": ("Quiz des capitales", "10 questions, Europe ou monde entier.",
                       "Quiz des capitales du monde et d'Europe, avec la liste · Meridio",
                       "Testez-vous sur les capitales de l'Union européenne, d'Europe ou du monde : 10 questions au hasard, puis la liste des pays et de leurs capitales."),
    "quiz-economie": ("Quiz économie", "18 questions, la réponse tout de suite.",
                      "Quiz économie : 18 questions de culture générale avec réponses · Meridio",
                      "Inflation, PIB, Bourse, dollar, Union européenne : testez-vous en 18 questions, avec la réponse et l'explication. Gratuit, sans inscription."),
    "convertisseur-euro": ("Convertisseur euro", "Euro, dollar, livre, franc suisse, yen, yuan.",
                           "Convertisseur euro dollar, livre, franc suisse : taux BCE du jour · Meridio",
                           "Convertissez des euros en dollars, livres, francs suisses, yens ou yuans, et l'inverse. Taux de référence de la BCE, avec leur date et la courbe."),
    "calcul-credit-immobilier": ("Mensualité de crédit", "Combien coûte un prêt par mois et au total.",
                                 "Calcul de mensualité de crédit immobilier : simulateur gratuit · Meridio",
                                 "Montant, durée, taux : la mensualité et le coût total de votre crédit tout de suite, sans inscription. Avec un tableau par durée et par taux."),
    "combien-emprunter": ("Combien emprunter ?", "Le montant possible selon votre mensualité.",
                          "Combien puis-je emprunter ? Calcul selon la mensualité · Meridio",
                          "Indiquez la mensualité que vous pouvez payer, le taux et la durée : le calculateur donne le montant du prêt. Gratuit, sans inscription."),
    "interets-composes": ("Intérêts composés", "Ce que devient une épargne avec le temps.",
                          "Calculateur d'intérêts composés avec versements mensuels · Meridio",
                          "Capital de départ, versement par mois, taux et durée : voyez ce que devient votre épargne, année après année. Formule expliquée."),
    "interets-livret-a": ("Intérêts du livret A", "Ce qu'il rapporte, et la règle des quinzaines.",
                          "Calcul des intérêts du livret A : règle des quinzaines · Meridio",
                          "Combien rapporte votre livret A sur un an, et pour un versement fait à telle date ? Calcul par quinzaine, valable aussi pour le LDDS et le LEP."),
    "objectif-epargne": ("Objectif d'épargne", "Combien mettre de côté chaque mois.",
                         "Combien épargner par mois pour atteindre son objectif ? Calcul · Meridio",
                         "10 000 € dans cinq ans ? Indiquez votre but, la durée et le taux : le calculateur donne la somme à mettre de côté chaque mois."),
    "calcul-pourcentage": ("Calcul de pourcentage", "Une part, une hausse, une remise.",
                           "Calculer un pourcentage : part, augmentation, remise · Meridio",
                           "20 % de 150, la hausse entre deux prix, le prix après remise : trois calculs tout de suite, avec la formule et des exemples."),
    "pouvoir-achat": ("Pouvoir d'achat", "Ce que l'inflation enlève à une somme ou à un salaire.",
                      "Calcul de perte de pouvoir d'achat avec l'inflation · Meridio",
                      "Combien vaudront 1 000 € dans dix ans ? Votre salaire suit-il les prix ? Deux calculs simples pour mesurer l'effet de l'inflation."),
    "prix-petrole": ("Prix du pétrole", "Le baril de Brent, sa courbe et le prix du litre.",
                     "Prix du baril de pétrole Brent : cours et courbe sur six mois · Meridio",
                     "Le dernier prix connu du baril de Brent, sa courbe sur six mois et sa valeur en euros par litre, avec la date et la source."),
}
# fiche -> outils à proposer en bas de page
LIENS = {"comprendre-inflation": ["pouvoir-achat", "interets-livret-a"], "comprendre-taux-interet": ["calcul-credit-immobilier", "combien-emprunter", "interets-livret-a"],
         "comprendre-banque-centrale": ["calcul-credit-immobilier"], "comprendre-dollar": ["convertisseur-euro"],
         "comprendre-bourse": ["interets-composes"], "comprendre-commerce-international": ["convertisseur-euro"],
         "comprendre-dette-publique": ["interets-composes"], "comprendre-union-europeenne": ["quiz-capitales"], "comprendre-mondialisation": ["quiz-capitales"],
         "comprendre-pib": ["calcul-pourcentage"], "geopolitique": ["quiz-capitales"], "institutions": ["quiz-capitales"], "comprendre-recession": ["pouvoir-achat"],
         "indicateurs": ["convertisseur-euro", "prix-petrole"], "marches": ["prix-petrole", "convertisseur-euro"],
         "macroeconomie": ["pouvoir-achat", "calcul-credit-immobilier"], "fil": ["convertisseur-euro"]}


def esc(s) -> str:
    return escape(str(s), quote=True)


def num(v: float, n: int = 0) -> str:
    return f"{v:,.{n}f}".replace(",", NB).replace(".", ",")


def eur(v: float, n: int = 0) -> str:
    return num(v, n) + NB + "€"


def jour(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day} {MONTHS[d.month - 1]} {d.year}"


def mensualite(c: float, ans: float, t: float) -> float:
    n = ans * 12
    return c * t / 1200 / (1 - (1 + t / 1200) ** -n) if t else c / n


def capital(m: float, ans: float, t: float) -> float:
    n = ans * 12
    return m * (1 - (1 + t / 1200) ** -n) / (t / 1200) if t else m * n


def epargne(c: float, v: float, t: float, ans: int) -> float:
    r, n = t / 1200, ans * 12
    return c * (1 + r) ** n + (v * ((1 + r) ** n - 1) / r if r else v * n)


# ---------- briques ----------
def champ(k: str, label: str, v, unit: str, step="any", mn=0, mx="") -> str:
    return (f'<label><span>{label}</span><span class="in"><input data-k="{k}" inputmode="decimal" min="{mn}" {f"max={chr(34)}{mx}{chr(34)}" if mx != "" else ""} '
            f'step="{step}" type="number" value="{v}"><i>{unit}</i></span></label>')


def res(*rows) -> str:
    return '<div aria-live="polite" class="res">' + "".join(
        f'<p{" class=big" if i == 0 else ""}><span>{l}</span><b data-o="{k}">{v}</b></p>' for i, (k, l, v) in enumerate(rows)) + "</div>"


def calc(kind: str, fields: str, out: str, data: str = "") -> str:
    return f'<div class="calc" data-calc="{kind}"{data}><form class="ch">{fields}</form>{out}</div>'


def table(head: list, rows: list) -> str:
    return ('<div class="tw"><table class="fx"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f'<td{" class=v" if i else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table></div>")


def courbe(title: str, name: str, unit: str, pts: list, source: str, color: str) -> str:
    d = {"title": title, "unit": unit, "source": source, "note": "", "step": False, "ref": None,
         "series": [{"name": name, "color": color, "points": [{"t": a, "v": b} for a, b in pts]}]}
    lo, hi = min(pts, key=lambda p: p[1]), max(pts, key=lambda p: p[1])
    n = 4 if hi[1] < 10 else 2
    return (f'<figure class="chart" data-chart="{esc(json.dumps(d, ensure_ascii=False))}"><h3>{title}</h3>'
            f'<div style="position:relative"><svg aria-label="{esc(title)}" role="img" style="height:260px;width:100%"></svg><div class="tip"></div></div>'
            f'<figcaption>Plus bas : {num(lo[1], n)} le {jour(lo[0])}. Plus haut : {num(hi[1], n)} le {jour(hi[0])}. Source : {source}.</figcaption></figure>')


def section(titre: str, corps: str) -> str:
    return f"<section><h2>{titre}</h2>{corps}</section>"


def cartes(ids, titre="D'autres outils gratuits") -> str:
    return (f'<section class="wrap autres"><h2>{titre}</h2><div class="og">'
            + "".join(f'<a href="#{i}"><b>{OUTILS[i][0]}</b><span>{OUTILS[i][1]}</span></a>' for i in ids) + "</div></section>")


def page(pid: str, h1: str, lede: str, outil: str, corps: str) -> str:
    return (f'<div class="view pg outil"><div class="wrap pgh"><p class="eyebrow"><a href="#outils">Outils</a></p><h1>{h1}</h1><p class="lede">{lede}</p></div>'
            f'<div class="wrap">{outil}</div><div class="wrap txt">{corps}</div>{cartes([i for i in OUTILS if i != pid][:8])}</div>')


# ---------- pages ----------
def p_devise(fx: dict, series: dict) -> str:
    usd, d = fx["USD"]["v"], jour(fx["USD"]["d"])
    opts = '<option value="EUR">Euro</option>' + "".join(f'<option value="{k}"{" selected" if k == "USD" else ""}>{NAMES[k][0].capitalize()}</option>' for k in NAMES if k in fx)
    o1 = opts.replace(" selected", "").replace('"EUR"', '"EUR" selected')
    fields = (champ("m", "Montant", 100, "")
              + f'<label><span>De</span><select data-k="a">{o1}</select></label><label><span>Vers</span><select data-k="b">{opts}</select></label>'
              + '<button class="btn" data-swap type="button">Inverser</button>')
    outil = calc("devise", fields, res(("r", "Résultat", f"{num(100 * usd, 2)} USD"), ("u", "Taux", f"1 EUR = {num(usd, 4)} USD")),
                 f' data-rates="{esc(json.dumps({"EUR": 1, **{k: v["v"] for k, v in fx.items()}}))}"')
    ks = [k for k in NAMES if k in fx]
    corps = f'<p class="small">Taux de référence de la BCE du {d}. Votre banque ou votre bureau de change applique son propre taux, avec souvent des frais.</p>'
    corps += section("Combien valent 10, 100 ou 1 000 euros ?",
                     table(["En euros"] + [NAMES[k][1].capitalize() for k in ks],
                           [[eur(m)] + [num(m * fx[k]["v"], 0 if k == "JPY" else 2) for k in ks] for m in (10, 50, 100, 500, 1000)]))
    corps += section("Et dans l'autre sens ?",
                     table(["Montant"] + [NAMES[k][1].capitalize() for k in ks],
                           [[num(m)] + [eur(m / fx[k]["v"], 2) for k in ks] for m in (10, 100, 1000)]))
    pts = series.get("usd", [])
    if len(pts) > 30:
        delta = (pts[-1][1] / pts[0][1] - 1) * 100
        corps += section("L'euro face au dollar depuis six mois",
                         f'<p>Depuis le {jour(pts[0][0])}, l\'euro a {"gagné" if delta > 0 else "perdu"} {num(abs(delta), 1)}{NB}% face au dollar.</p>'
                         + courbe("Un euro en dollars", "EUR/USD", "", pts, "BCE", "#4fd8eb"))
    corps += section("Que veut dire « 1 euro = " + num(usd, 2) + " dollar » ?",
                     "<p>C'est le nombre de dollars qu'on obtient avec un euro. Si ce chiffre monte, l'euro est plus fort : un voyage aux États-Unis et les achats payés en dollars coûtent moins cher. "
                     "S'il baisse, c'est l'inverse.</p><p>Pour aller plus loin : <a href=\"#comprendre-dollar\">pourquoi le dollar domine le monde</a>.</p>")
    return page("convertisseur-euro", "Convertisseur euro, dollar et autres monnaies", f"100 euros valent {num(100 * usd, 2)} dollars, au taux de la BCE du {d}.", outil, corps)


def p_credit() -> str:
    c, a, t = 200000, 20, 3.5
    m = mensualite(c, a, t)
    outil = calc("credit", champ("c", "Montant emprunté", c, "€", 1000) + champ("a", "Durée", a, "ans", 1, 1, 40) + champ("t", "Taux du crédit", t, "%", 0.05, 0, 25),
                 res(("m", "Par mois", eur(m)), ("i", "Total des intérêts", eur(m * a * 12 - c)), ("s", "Somme remboursée", eur(m * a * 12))))
    corps = '<p class="small">Hors assurance, frais de dossier et garantie. Résultat indicatif : seule l\'offre de la banque fait foi.</p>'
    corps += section("Mensualité pour 100 000 € empruntés", "<p>Pour 200 000 €, multipliez par deux. Pour 250 000 €, par 2,5.</p>"
                     + table(["Taux"] + [f"{y} ans" for y in (10, 15, 20, 25)],
                             [[f"{num(r, 1)}{NB}%"] + [eur(mensualite(100000, y, r)) for y in (10, 15, 20, 25)] for r in (2, 2.5, 3, 3.5, 4, 4.5)]))
    x, y = mensualite(c, 15, t), mensualite(c, 25, t)
    corps += section("Faut-il emprunter sur 15 ou 25 ans ?",
                     f"<p>Avec 200 000 € à 3,5{NB}%, vous payez {eur(x)} par mois sur 15 ans, et {eur(y)} sur 25 ans. La mensualité est plus légère, mais les intérêts passent de "
                     f"{eur(x * 180 - c)} à {eur(y * 300 - c)}. Une durée longue coûte donc bien plus cher au total.</p>")
    corps += section("Comment la mensualité est calculée",
                     "<p>Chaque mois, la banque compte les intérêts sur ce qu'il reste à rembourser. Au début, vous payez surtout des intérêts. À la fin, surtout du capital.</p>"
                     "<p>La formule : capital × taux mensuel ÷ (1 − (1 + taux mensuel) puissance −nombre de mois). Le taux mensuel est le taux annuel divisé par 12.</p>"
                     "<p>Pourquoi les taux montent ou baissent : <a href=\"#comprendre-taux-interet\">la fiche sur les taux d'intérêt</a>.</p>")
    return page("calcul-credit-immobilier", "Calculer la mensualité d'un crédit", f"200 000 € sur 20 ans à 3,5{NB}%, c'est {eur(m)} par mois. Changez les chiffres pour voir votre cas.", outil, corps)


def p_emprunter() -> str:
    m, a, t = 1000, 20, 3.5
    cap = capital(m, a, t)
    outil = calc("emprunt", champ("m", "Mensualité possible", m, "€", 10) + champ("a", "Durée", a, "ans", 1, 1, 40) + champ("t", "Taux du crédit", t, "%", 0.05, 0, 25),
                 res(("c", "Vous pouvez emprunter", eur(cap)), ("i", "Total des intérêts", eur(m * a * 12 - cap)), ("s", "Somme remboursée", eur(m * a * 12))))
    corps = '<p class="small">Hors assurance et frais. La banque regarde aussi vos revenus, vos charges et votre apport : ce résultat n\'est pas un accord de prêt.</p>'
    corps += section(f"Combien emprunter selon la mensualité, à 3,5{NB}%", table(["Par mois"] + [f"{y} ans" for y in (15, 20, 25)],
                     [[eur(v)] + [eur(round(capital(v, y, t), -2)) for y in (15, 20, 25)] for v in (500, 700, 800, 1000, 1200, 1500, 2000)])
                     + '<p class="small">Montants arrondis à la centaine.</p>')
    corps += section("Ce que change un point de taux", f"<p>Avec 1 000 € par mois sur 20 ans, vous empruntez {eur(round(capital(1000, 20, 3), -2))} à 3{NB}%, mais {eur(round(capital(1000, 20, 4), -2))} à 4{NB}%. "
                     f"Un point de plus vous enlève donc environ {eur(round(capital(1000, 20, 3) - capital(1000, 20, 4), -2))}.</p>"
                     '<p>Vous connaissez déjà le montant ? <a href="#calcul-credit-immobilier">Calculez la mensualité</a>.</p>')
    return page("combien-emprunter", "Combien puis-je emprunter ?", f"Avec 1 000 € par mois pendant 20 ans à 3,5{NB}%, vous pouvez emprunter environ {eur(round(cap, -2))}.", outil, corps)


def p_interets() -> str:
    c, v, t, a = 1000, 100, 3, 10
    f = epargne(c, v, t, a)
    outil = calc("epargne", champ("c", "Somme de départ", c, "€", 100) + champ("v", "Versement par mois", v, "€", 10) + champ("t", "Taux par an", t, "%", 0.1, 0, 30) + champ("a", "Durée", a, "ans", 1, 1, 60),
                 res(("f", "À la fin", eur(f)), ("p", "Ce que vous avez versé", eur(c + v * a * 12)), ("i", "Intérêts gagnés", eur(f - c - v * a * 12))))
    corps = '<p class="small">Taux supposé fixe, intérêts ajoutés chaque mois, avant impôts et frais. Un placement réel peut rapporter moins, ou perdre de la valeur. Ceci n\'est pas un conseil en investissement.</p>'
    corps += section("Ce que devient 1 000 € sans y toucher", table(["Taux par an"] + [f"{y} ans" for y in (5, 10, 20, 30)],
                     [[f"{r}{NB}%"] + [eur(epargne(1000, 0, r, y)) for y in (5, 10, 20, 30)] for r in (1, 2, 3, 4, 5)]))
    corps += section("Intérêts simples ou composés ?",
                     f"<p>Avec des intérêts simples, seule la somme de départ rapporte. À 5{NB}% par an, 1 000 € donnent 50 € chaque année, soit 2 500 € au bout de 30 ans.</p>"
                     f"<p>Avec des intérêts composés, les intérêts rapportent à leur tour. Au bout de 30 ans, vous avez {eur(epargne(1000, 0, 5, 30))}. Plus la durée est longue, plus l'écart se creuse.</p>")
    corps += section("Et l'inflation ?", '<p>Si votre épargne rapporte 2 % et que les prix montent de 3 %, vous perdez du pouvoir d\'achat malgré les intérêts. <a href="#pouvoir-achat">Faites le calcul avec votre somme</a>.</p>')
    return page("interets-composes", "Calculateur d'intérêts composés", f"1 000 € au départ, 100 € par mois, 3{NB}% par an : {eur(f)} au bout de 10 ans.", outil, corps)


def p_pouvoir() -> str:
    s, i, a = 1000, 2, 10
    r = s / (1 + i / 100) ** a
    outil = ('<h2 class="ct">Une somme gardée de côté</h2>' + calc("inflation", champ("s", "Somme", s, "€", 100) + champ("i", "Hausse des prix par an", i, "%", 0.1, 0, 50) + champ("a", "Durée", a, "ans", 1, 1, 60),
             res(("r", "Elle achètera comme", eur(r)), ("p", "Perte de pouvoir d'achat", eur(s - r)), ("n", "Pour acheter autant, il faudra", eur(s * (1 + i / 100) ** a))))
             + '<h2 class="ct">Votre salaire face aux prix</h2>' + calc("salaire", champ("s", "Salaire par mois", 2000, "€", 10) + champ("h", "Hausse du salaire", 2, "%", 0.1, -50, 200) + champ("i", "Hausse des prix", 3, "%", 0.1, 0, 50),
             res(("d", "Pouvoir d'achat", f"−{num((1 - 1.02 / 1.03) * 100, 1)}{NB}%"), ("m", "Soit, par mois", "−" + eur(2000 - 2000 * 1.02 / 1.03)))))
    corps = '<p class="small">Calcul théorique avec une hausse des prix identique chaque année. L\'inflation réelle change d\'une année à l\'autre et selon ce que vous achetez.</p>'
    corps += section("Ce que valent 1 000 € avec le temps", table(["Inflation par an"] + [f"{y} ans" for y in (5, 10, 20, 30)],
                     [[f"{q}{NB}%"] + [eur(1000 / (1 + q / 100) ** y) for y in (5, 10, 20, 30)] for q in (1, 2, 3, 4, 5)]))
    corps += section("Votre salaire doit-il monter autant que les prix ?", f"<p>Oui, pour garder le même pouvoir d'achat. Si les prix montent de 3{NB}% et votre salaire de 2{NB}%, vous gagnez plus d'euros mais vous achetez un peu moins.</p>"
                     '<p>D\'où vient la hausse des prix : <a href="#comprendre-inflation">la fiche sur l\'inflation</a>.</p>')
    return page("pouvoir-achat", "Pouvoir d'achat : ce que l'inflation vous enlève", f"Avec 2{NB}% d'inflation par an, 1 000 € n'achètent plus que l'équivalent de {eur(r)} au bout de 10 ans.", outil, corps)


LIVRETS = (1.7, "2026-08-01", 2.5, 22950, 12000)  # taux livret A et LDDS, depuis le, taux LEP, plafonds livret A et LDDS. À revoir le 1er février et le 1er août.
BDF = "https://www.banque-france.fr/fr/a-votre-service/particuliers/connaitre-pratiques-bancaires-assurance/"


def quinzaines(j: int, m: int) -> int:
    """Quinzaines complètes entre un versement et le 31 décembre : il compte à partir du 16, ou du 1er du mois suivant."""
    return 24 - ((m - 1) * 2 + (1 if j <= 15 else 2))


def debut(j: int, m: int) -> str:
    return f"16 {MONTHS[m - 1]}" if j <= 15 else (f"1er {MONTHS[m]}" if m < 12 else "1er janvier suivant")


def p_livret() -> str:
    t, d, lep, pa, pl = LIVRETS
    s, v, j, m = 10000, 1000, 10, 3
    q = quinzaines(j, m)
    outil = ('<h2 class="ct">Une somme laissée toute l\'année</h2>' + calc("livret", champ("s", "Somme au 1er janvier", s, "€", 100) + champ("t", "Taux par an", t, "%", 0.1, 0, 30),
             res(("i", "Intérêts au 31 décembre", eur(s * t / 100, 2)), ("m", "Soit, par mois", eur(s * t / 1200, 2)), ("f", "Sur le livret après", eur(s * (1 + t / 100), 2))))
             + '<h2 class="ct">Un versement en cours d\'année</h2>' + calc("quinzaine", champ("s", "Versement", v, "€", 100) + champ("j", "Jour", j, "", 1, 1, 31) + champ("m", "Mois (1 à 12)", m, "", 1, 1, 12) + champ("t", "Taux par an", t, "%", 0.1, 0, 30),
             res(("i", "Intérêts au 31 décembre", eur(v * t / 100 * q / 24, 2)), ("d", "L'argent rapporte à partir du", debut(j, m)), ("q", "Quinzaines comptées", str(q)))))
    corps = (f'<p class="small">Taux du livret A et du LDDS : {num(t, 1)} % depuis le {jour(d)}. Taux du LEP : {num(lep, 1)} %. Le taux peut changer en cours d\'année : ce calcul le suppose fixe. '
             f'Sources : Banque de France, pages <a href="{BDF}epargne/livret-a" rel="noopener" target="_blank">livret A</a>, <a href="{BDF}livret-de-developpement-durable-et-solidaire-ldds" rel="noopener" target="_blank">LDDS</a> '
             f'et <a href="{BDF}epargne/livrets-epargne-populaire" rel="noopener" target="_blank">LEP</a>, lues le 31 décembre 2026.</p>')
    corps += section("Ce que rapporte un livret en un an", table(["Sur le livret", f"Livret A, LDDS ({num(t, 1)} %)", f"LEP ({num(lep, 1)} %)"],
                     [[eur(x), eur(x * t / 100, 2) + ("" if x <= pl else " (livret A seul)"), eur(x * lep / 100, 2) if x <= 10000 else "au-dessus du plafond"] for x in (1000, 3000, 5000, 10000, pa)]))
    corps += section("La règle des quinzaines", "<p>La banque ne compte pas les jours. Elle coupe chaque mois en deux : du 1er au 15, puis du 16 à la fin. L'argent rapporte seulement s'il reste sur le livret pendant toute la quinzaine.</p>"
                     f"<p>Un versement fait le 10 mars rapporte à partir du 16 mars. Fait le 17 mars, il rapporte à partir du 1er avril.</p>"
                     "<p>Pour un retrait, c'est l'inverse. Les intérêts s'arrêtent à la fin de la quinzaine d'avant. Si vous retirez le 14, la quinzaine commencée le 1er est perdue pour cette somme. En attendant le 16, vous la gardez.</p>")
    corps += section("Quand verser, quand retirer ?", "<p>Versez juste avant le 1er ou le 16. Retirez juste après, le 1er ou le 16. Un virement peut prendre un jour ou deux : gardez un peu de marge.</p>"
                     f"<p>L'enjeu reste petit. Une quinzaine perdue sur 1 000 € coûte {eur(1000 * t / 2400, 2)} à {num(t, 1)} %.</p>")
    corps += section("Quand les intérêts arrivent-ils ?", "<p>Une fois par an, le 31 décembre. Ils s'ajoutent alors à la somme et rapportent à leur tour l'année suivante. Ils sont nets d'impôts et de prélèvements sociaux.</p>"
                     f"<p>Le livret A est plafonné à {eur(pa)}. Une fois le plafond atteint, vous ne pouvez plus verser, mais le livret continue de rapporter.</p>")
    corps += section("Et si les prix montent plus vite ?", '<p>Un livret à 1,7 % quand les prix montent de 3 % fait perdre du pouvoir d\'achat. <a href="#pouvoir-achat">Mesurez l\'effet sur votre somme</a>. Pour une durée plus longue, voyez <a href="#interets-composes">les intérêts composés</a>.</p>')
    return page("interets-livret-a", "Combien rapporte votre livret A ?", f"{eur(s)} laissés toute l'année sur un livret A à {num(t, 1)} % rapportent {eur(s * t / 100)}. Pour un versement en cours d'année, la date compte.", outil, corps)


def p_petrole(rates: dict, fx: dict, series: dict) -> str:
    b, pts, usd = rates["brent"], series["brent"], fx["USD"]["v"]
    v, d = b["v"], jour(b["d"])
    mois = next((p for p in reversed(pts) if (dt.date.fromisoformat(pts[-1][0]) - dt.date.fromisoformat(p[0])).days >= 30), pts[0])
    delta = (pts[-1][1] / mois[1] - 1) * 100
    lit = v / usd / 158.987
    corps = section("La courbe sur six mois", f'<p>Le baril a {"pris" if delta > 0 else "perdu"} {num(abs(delta), 1)}{NB}% depuis le {jour(mois[0])}.</p>' + courbe("Baril de Brent, en dollars", "Brent", "$", pts, "EIA, via FRED", "#f2c14e"))
    corps += section("Et en euros ?", table(["Mesure", "Valeur"], [["Un baril en dollars", f"{num(v, 2)}{NB}$"], ["Un baril en euros", eur(v / usd, 2)], ["Un litre de pétrole brut, en euros", eur(lit, 2)]])
                     + f'<p class="small">Un baril contient environ 159 litres. Euro au taux de la BCE du {jour(fx["USD"]["d"])}.</p>')
    corps += section("Pourquoi l'essence coûte-t-elle bien plus que le pétrole brut ?", "<p>À la pompe, vous payez aussi le raffinage, le transport, la distribution et les taxes. "
                     "Le prix du brut ne fait donc qu'une partie du prix du litre. Quand il baisse de 10 %, l'essence baisse moins, et avec un peu de retard.</p>")
    corps += section("Qu'est-ce que le Brent ?", "<p>C'est le pétrole de la mer du Nord. Une grande partie des prix mondiaux se cale sur le sien.</p><p>Les autres repères du jour : <a href=\"#indicateurs\">taux, inflation et marchés</a>.</p>")
    return page("prix-petrole", "Prix du baril de pétrole", f"Le baril de Brent vaut {num(v, 2)} dollars. C'est le dernier prix publié, celui du {d}.",
                res(("", "Baril de Brent", f"{num(v, 2)}{NB}$"), ("", "En euros", eur(v / usd, 2)), ("", "Le litre de brut", eur(lit, 2))), corps)


def p_quiz(P: dict, base: str) -> str:
    qs = croissance.quizzes(P)
    out = ""
    for i, q in enumerate(qs, 1):
        name = P[q["page"]]["t"].split(" · ")[0]
        out += (f'<fieldset data-quiz="{q["good"]}"><legend>{i}. {esc(q["q"])}</legend><div class="qo">' + "".join(f'<button type="button">{esc(o)}</button>' for o in q["options"])
                + f'</div><p aria-live="polite" class="qz" hidden></p><p class="ql"><a href="#{q["page"]}">{esc(name)}</a></p></fieldset>')
    url = base + "quiz-economie.html"
    outil = (f'<div class="quizz" data-score="{len(qs)}">{out}<div aria-live="polite" class="score" hidden><b></b><p></p>'
             f'<button class="btn kofi" data-share="{esc(url)}" data-title="Quiz économie Meridio" type="button">Partager mon score</button></div></div>')
    return page("quiz-economie", "Quiz : êtes-vous bon en économie ?", f"{len(qs)} questions simples sur l'argent, les prix et le monde. La réponse s'affiche tout de suite.", outil,
                '<p>Vous avez raté une question ? Le lien sous chaque réponse mène à la fiche qui l\'explique. Toutes les fiches sont dans <a href="#comprendre">Comprendre</a>.</p>')


def _jeu(mode: str, data: dict, avant: str, base: str) -> str:
    url = f"{base}{'defi-du-jour' if mode == 'defi' else 'quiz-capitales'}.html"
    return (f'<div class="jeu" data-jeu="{mode}" data-pool="{esc(json.dumps(data, ensure_ascii=False, separators=(",", ":")))}">{avant}<div class="j2"><div class="jg3">{relief.globe({"focus": [30, 10, 4.3], "jour": 10}, "Globe 3D : il se tourne vers le pays de la question")}</div><div class="jc"><div class="jq" tabindex="-1"></div>'
            f'<div class="score" hidden><b></b><p class="gr"></p><p></p><button class="btn kofi" data-share="{esc(url)}" data-title="Meridio" type="button">Partager mon score</button>'
            + ('<button class="btn" data-rejouer type="button">Rejouer</button>' if mode != "defi" else "") + "</div></div></div></div>")


def _zones() -> dict:
    return {z: [[*x, *capitales.XY[x[0]]] for x in v if x[0] not in capitales.FACILES] for z, v in capitales.ZONES.items()}


def p_defi(P: dict, base: str) -> str:
    eco = [[q["q"], q["options"], q["good"]] for q in croissance.quizzes(P)]
    outil = _jeu("defi", {"c": _zones(), "e": eco}, "", base)
    corps = section("Comment ça marche", "<p>Cinq questions par jour : quatre capitales et une question d'économie. Tout le monde a les mêmes. Le défi change à minuit, heure de Paris.</p>"
                    "<p>À la fin, partagez votre score : il montre vos réussites sans donner les réponses.</p>")
    corps += section("Pour s'entraîner", '<p>Le <a href="#quiz-capitales">quiz des capitales</a> et sa liste de pays, ou le <a href="#quiz-economie">quiz économie</a> en 18 questions.</p>')
    return page("defi-du-jour", "Le défi du jour", "Cinq questions, une minute. Combien aurez-vous de bonnes réponses ?", outil, corps)


def p_capitales(base: str) -> str:
    ch = ('<div aria-label="Choisir la zone" class="zones" role="group">' + "".join(
        f'<button aria-pressed="{"true" if i == 0 else "false"}" class="btn" data-zone="{k}" type="button">{l}</button>'
        for i, (k, l) in enumerate((("monde", "Monde entier"), ("europe", "Toute l'Europe"), ("ue", "Union européenne")))) + "</div>")
    corps = ""
    for z, v in capitales.ZONES.items():
        titre = {"Union européenne": "Les 27 capitales de l'Union européenne", "Reste de l'Europe": "Autres capitales d'Europe", "Afrique": "Capitales d'Afrique", "Amériques": "Capitales des Amériques",
                 "Asie et Moyen-Orient": "Capitales d'Asie et du Moyen-Orient", "Océanie": "Capitales d'Océanie"}[z]
        corps += section(titre, '<ul class="caps">' + "".join(f"<li><span>{esc(a)}</span><b>{esc(b)}</b></li>" for a, b in v) + "</ul>")
    corps += ('<p class="small">Cette liste n\'est pas complète. Nous avons laissé de côté les pays dont la capitale est contestée, double ou en train de changer.</p>')
    n = sum(map(len, capitales.ZONES.values()))
    return page("quiz-capitales", "Quiz des capitales", f"Dix questions au hasard parmi {n} pays. La liste est plus bas, mais essayez d'abord sans regarder.", _jeu("capitales", {"c": _zones()}, ch, base), corps)


def p_objectif() -> str:
    def mois(b, c, t, a):
        r, n = t / 1200, a * 12
        k = (1 + r) ** n
        return max(0, (b - c * k) * r / (k - 1) if r else (b - c) / n)
    b, c, t, a = 10000, 0, 2, 5
    m = mois(b, c, t, a)
    outil = calc("objectif", champ("b", "Votre objectif", b, "€", 100) + champ("c", "Déjà de côté", c, "€", 100) + champ("a", "Dans", a, "ans", 1, 1, 60) + champ("t", "Taux par an", t, "%", 0.1, 0, 30),
                 res(("m", "À épargner par mois", eur(m)), ("v", "Total de vos versements", eur(m * a * 12)), ("i", "Apporté par les intérêts", eur(b - c - m * a * 12))))
    corps = "<p class=\"small\">Taux supposé fixe, intérêts ajoutés chaque mois, avant impôts et frais. Ceci n'est pas un conseil en investissement.</p>"
    corps += section(f"Combien par mois, avec un taux de 2{NB}% ?", table(["Objectif"] + [f"En {y} ans" for y in (2, 5, 10)], [[eur(v)] + [eur(mois(v, 0, 2, y)) for y in (2, 5, 10)] for v in (1000, 3000, 5000, 10000, 20000, 50000)]))
    corps += section("Commencer tôt change beaucoup", f"<p>Pour avoir 10 000 €, il faut {eur(mois(b, 0, 2, 5))} par mois pendant cinq ans, ou {eur(mois(b, 0, 2, 10))} pendant dix ans. Plus la durée est longue, plus l'effort est léger, et plus les intérêts aident.</p>"
                     '<p>À l\'inverse, vous connaissez votre versement ? <a href="#interets-composes">Voyez ce qu\'il devient</a>. Vous épargnez sur un livret A ? <a href="#interets-livret-a">Calculez ses intérêts</a>.</p>')
    return page("objectif-epargne", "Combien épargner par mois ?", f"Pour avoir 10 000 € dans 5 ans à 2{NB}%, il faut mettre {eur(m)} de côté chaque mois.", outil, corps)


def p_pourcent() -> str:
    outil = ('<h2 class="ct">Prendre un pourcentage</h2>' + calc("part", champ("p", "Pourcentage", 20, "%") + champ("n", "Du nombre", 150, ""), res(("r", "Résultat", "30")))
             + '<h2 class="ct">Mesurer une hausse ou une baisse</h2>' + calc("evolution", champ("a", "Avant", 80, "") + champ("b", "Après", 100, ""), res(("r", "Évolution", f"+25{NB}%"), ("d", "Différence", "+20")))
             + '<h2 class="ct">Prix après une remise</h2>' + calc("remise", champ("x", "Prix de départ", 60, "€") + champ("p", "Remise", 30, "%", "any", 0, 100), res(("r", "Vous payez", eur(42, 2)), ("e", "Vous économisez", eur(18, 2)))))
    corps = section("Les formules", f"<p>Une part : nombre × pourcentage ÷ 100. Ainsi, 20{NB}% de 150 font 150 × 20 ÷ 100 = 30.</p>"
                    f"<p>Une évolution : (après − avant) ÷ avant × 100. De 80 à 100, la hausse est de 25{NB}%.</p><p>Une remise : prix × (1 − pourcentage ÷ 100). 60 € avec 30{NB}% de remise font 42 €.</p>")
    corps += section("Prix après remise", table(["Prix"] + [f"−{r}{NB}%" for r in (10, 20, 30, 50, 70)], [[eur(x)] + [eur(x * (100 - r) / 100, 2) for r in (10, 20, 30, 50, 70)] for x in (10, 20, 50, 100, 200)]))
    corps += section(f"Pourquoi −50{NB}% puis +50{NB}% ne ramènent pas au départ", f"<p>100 € moins 50{NB}% font 50 €. Mais 50 € plus 50{NB}% font 75 €. Le second pourcentage s'applique à une somme plus petite. Pour revenir à 100 €, il faut une hausse de 100{NB}%.</p>"
                     "<p>C'est aussi pour cela que deux remises ne s'additionnent pas : 20 % puis 10 % font 28 % de remise, pas 30 %.</p>")
    corps += section("Pourcentage ou point ?", '<p>Un taux qui passe de 2 % à 3 % gagne un point. Mais il a augmenté de 50 %. Dans l\'actualité, les deux mots sont souvent confondus. Voir aussi <a href="#dictionnaire">le dictionnaire</a>.</p>')
    return page("calcul-pourcentage", "Calculer un pourcentage", "Une part, une évolution ou une remise : tapez vos chiffres, le résultat s'affiche.", outil, corps)


def hub() -> str:
    return ('<div class="view pg outil"><div class="wrap pgh"><p class="eyebrow">Gratuit, sans inscription</p><h1>Outils et quiz</h1>'
            '<p class="lede">Des jeux rapides et des calculs simples pour votre argent. Rien de ce que vous tapez n\'est enregistré.</p></div>' + cartes(OUTILS, "Choisissez un outil") + "</div>")


def apply(P: dict, rates: dict, fx: dict, series: dict, base: str) -> None:
    pages = {"calcul-credit-immobilier": p_credit(), "combien-emprunter": p_emprunter(), "interets-composes": p_interets(),
             "pouvoir-achat": p_pouvoir(), "quiz-economie": p_quiz(P, base),
             "defi-du-jour": p_defi(P, base), "quiz-capitales": p_capitales(base), "objectif-epargne": p_objectif(), "interets-livret-a": p_livret(), "calcul-pourcentage": p_pourcent()}
    if "USD" in fx:
        pages["convertisseur-euro"] = p_devise(fx, series)
        if "brent" in rates and series.get("brent"):
            pages["prix-petrole"] = p_petrole(rates, fx, series)
    for k in [k for k in OUTILS if k not in pages]:  # donnée absente : ni page ni lien mort
        OUTILS.pop(k)
    for pid, h in pages.items():
        h = re.sub(r">[^<]+<", lambda m: re.sub(r"(?<=\d) (?=\d{3}\b|[€%])| (?=[?!:;»])|(?<=«) ", NB, m.group(0)), h)  # jamais « 100 / 000 € » sur deux lignes
        P[pid] = {"t": OUTILS[pid][2], "d": OUTILS[pid][3], "h": h, "outil": True}
    P["outils"] = {"t": "Outils et quiz gratuits : défi du jour, convertisseur, crédit, épargne · Meridio", "h": hub(),
                   "d": "Défi du jour, quiz des capitales, convertisseur de monnaies, crédit, épargne, pourcentages et pouvoir d'achat. Gratuit, sans inscription."}
    for pid, ids in LIENS.items():
        ids = [i for i in ids if i in OUTILS]
        if pid in P and ids:
            P[pid]["h"] += cartes(ids + ["quiz-economie", "defi-du-jour"], "À essayer")
    vus = set()
    for pid, p in reversed(list(P.items())):  # articles du lundi, du plus récent au plus ancien : liens dans les deux sens
        ids = [i for i in p.get("outils", []) if i in pages]
        if not ids:
            continue
        p["h"] += cartes(ids + ["defi-du-jour"], "Faites le calcul pour vous")
        for i in set(ids) - vus:
            vus.add(i)
            P[i]["h"] += f'<section class="wrap" style="padding-bottom:40px"><p class="eyebrow">À lire aussi</p><p style="font-size:18px;margin:6px 0 0"><a href="#{pid}" style="color:var(--cy,#4fd8eb)">{esc(p["titre"])}</a></p></section>'
