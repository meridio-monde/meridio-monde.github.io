#!/usr/bin/env python3
"""Construit la version publique de Meridio dans dist/.

Chaque matin (GitHub Actions) :
  1. collecte les titres des flux publics listés dans config.json (titre, lien, date : rien d'autre) ;
  2. récupère les taux de change de référence publiés par la BCE ;
  3. régénère le fil, la une, les pages légales, une page HTML par sujet (référencement),
     le plan du site, robots.txt et le flux RSS.

Aucune dépendance externe : Python 3.11+ suffit. Si un flux ne répond pas, il est ignoré ;
si aucun ne répond, le fil de la veille est conservé et sa date n'est pas modifiée.
Option : --offline pour construire sans réseau (tests).
"""
from __future__ import annotations

import base64
import csv
import datetime as dt
import email.utils
import hashlib
import html
import io
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.request
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

import articles
import croissance
import outils
import relief
import fraicheur

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DIST = ROOT / "dist"
DATA = ROOT / "data"
PARIS = ZoneInfo("Europe/Paris")
NOW = dt.datetime.now(dt.timezone.utc)
OFFLINE = "--offline" in sys.argv
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

RUBRICS = {
    "geopolitique": ("Géopolitique", "#ff7a5c"),
    "macroeconomie": ("Macroéconomie", "#4fd8eb"),
    "marches": ("Marchés & Finance", "#f2c14e"),
    "entreprises": ("Entreprises", "#b49cff"),
    "technologie": ("Technologie & IA", "#5b8cff"),
    "energie-climat": ("Énergie & Climat", "#6fd39a"),
    "societe": ("Société", "#ff8fb6"),
    "sciences": ("Sciences", "#8fe3ff"),
}
# Mots-clés (sans accents, en minuscules) : le premier groupe qui correspond l'emporte.
KEYWORDS = [
    ("marches", "bourse, bourses, wall street, cac 40, nasdaq, s&p 500, dow jones, nikkei, marche obligataire, obligataire, obligations d'etat, marche des actions, marches actions, actions europeennes, actions americaines, rachat d'actions, actionnaires, marches financiers, investisseurs, krach, introduction en bourse, capitalisation, valorisation, cotation, devise, devises, dollar, zone euro, euro face au, yen, yuan, bitcoin, cryptomonnaie, cryptomonnaies, cryptoactifs, cours de l'or, taux a 10 ans, epargne, livret a, assurance-vie, placements, fonds d'investissement, banques"),
    ("macroeconomie", "inflation, bce, fed, reserve federale, banque centrale, banque d'angleterre, banque du japon, taux directeur, taux directeurs, croissance, pib, recession, chomage, emploi, budget, deficit, dette publique, fmi, ocde, banque mondiale, economie, economique, salaires, pouvoir d'achat, droits de douane, douanes"),
    ("energie-climat", "petrole, brent, gaz, opep, energie, electricite, nucleaire, climat, climatique, cop, rechauffement, carbone, emissions, renouvelable, solaire, eolien, secheresse, canicule, inondations"),
    ("technologie", "intelligence artificielle, ia, openai, nvidia, puce, puces, semi-conducteurs, numerique, cyberattaque, technologie, logiciel, apple, google, microsoft, meta, tiktok, internet, donnees personnelles"),
    ("entreprises", "entreprise, entreprises, pdg, resultats annuels, resultats trimestriels, resultats financiers, resultat net, chiffre d'affaires, benefice, rachat, fusion, acquisition, licenciements, usine, constructeur, stellantis, renault, airbus, totalenergies, lvmh, faillite"),
    ("sciences", "science, scientifique, scientifiques, etude, chercheurs, espace, nasa, esa, fusee, telescope, sante, virus, vaccin, epidemie, medecine, decouverte"),
    ("geopolitique", "guerre, ambassadeur, ambassadrice, russe, russes, finlande, armee, militaire, frappe, frappes, missile, missiles, otan, onu, sanctions, diplomatie, sommet, president, election, elections, gouvernement, ministre, parlement, ukraine, russie, israel, gaza, iran, chine, etats-unis, trump, poutine, conflit, cessez-le-feu, attaque, attentat, terrorisme, terroriste, otages, coup d'etat, opposition, desarmement, diplomate, ambassade, frontiere, liban, hezbollah, syrie, irak, yemen, arabie saoudite, turquie, egypte, israelien, palestinien, palestiniens, hamas, cisjordanie, venezuela, cuba, mexique, bresil, argentine, colombie, coree du nord, coree du sud, japon, taiwan, inde, pakistan, afghanistan, bangladesh, birmanie, soudan, mali, niger, burkina faso, rdc, congo, ethiopie, nigeria, afrique du sud, serbie, kosovo, pologne, hongrie, allemagne, royaume-uni, europe, union europeenne, bruxelles, kremlin, maison blanche, pekin, washington, moscou, kiev, kramatorsk, zelensky, macron, vance, nunez, barrot, lecornu, moyen-orient, haiti, jordanie, indonesie, senegal, cameroun, tunisie"),
    ("societe", "justice, proces, greve, manifestation, education, ecole, migrants, migration, refugies, droits des femmes, logement, pauvrete, mobilisation, vie chere, colere sociale, peine de mort, execution, religion, masculinisme"),
]
EXCLUDE = [w.strip() for w in "football, handball, hand, euro de hand, euro de football, volley, volley-ball, natation, ski, biathlon, judo, athletisme, boxe, golf, sport, sportif, sportive, match, championnat, coupe du monde, medaille, ligue 1, ligue des champions, mondial de football, tennis, rugby, basket, cyclisme, tour de france, jeux olympiques, formule 1, ballon d'or, mercato, people, horoscope, meteo, recette, faits divers, cinema, festival, buche, buches, gastronomie, chef etoile, defile de mode, concert, album, serie tele, replay, telerealite, loto, insolite".split(",")]
SOURCE_DEFAULT = {"BCE": "macroeconomie", "Réserve fédérale": "macroeconomie", "Le Monde · Économie": "macroeconomie",
                  "Le Monde · Planète": "energie-climat", "Le Monde · Sciences": "sciences", "Le Monde · Pixels": "technologie",
                  "Le Monde · Argent": "marches"}
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MONTHS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
GITHUB_HOST = "GitHub, Inc., 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis (github.com)"


# ---------- utilitaires ----------
def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def plain(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def fr_date(d: dt.datetime, hour=False, long=False) -> str:
    d = d.astimezone(PARIS)
    if long:
        out = f"{DAYS[d.weekday()].capitalize()} {d.day} {MONTHS_LONG[d.month - 1]} {d.year}"
    else:
        out = f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    return out + (f" · {d.hour} h {d.minute:02d}" if hour else "")


def base_url() -> str:
    u = (os.environ.get("SITE_URL") or CFG.get("site_url") or "").strip()
    if CFG.get("custom_domain"):
        u = "https://" + CFG["custom_domain"].strip("/") + "/"
    return (u.rstrip("/") + "/") if u else ""


def repo_url() -> str:
    r = os.environ.get("GITHUB_REPOSITORY", "").strip()
    return f"https://github.com/{r}" if r else ""


def contact_html() -> str:
    mail = CFG.get("contact_email", "").strip()
    if mail:
        return f'<a href="mailto:{esc(mail)}">{esc(mail)}</a>'
    if repo_url():
        return f'le formulaire de signalement du projet (<a href="{repo_url()}/issues/new" rel="noopener" target="_blank">ouvrir un message</a>)'
    return "[adresse de contact à renseigner dans config.json]"


def get(url: str, timeout=20) -> bytes:
    ua = "MeridioBot/1.0 (agregateur de titres; " + (base_url() or "site en construction") + ")"
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/rss+xml, application/xml, text/xml, text/csv, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000)
    if raw[:2] == b"\x1f\x8b":  # certains serveurs compressent sans qu'on le demande
        raw = zlib.decompressobj(31).decompress(raw, 20_000_000)
    elif raw[:1] not in (b"<", b"\xef") and b"<" not in raw[:200] and "csv" not in url:
        print(f"  ? réponse inattendue de {url} : {raw[:12]!r}", file=sys.stderr)
    return raw


# ---------- collecte du fil ----------
def parse_date(s: str | None):
    if not s:
        return None
    s = s.strip()
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_feed(raw: bytes):
    root = ET.fromstring(raw)
    for el in root.iter():
        name = local(el.tag)
        if name not in ("item", "entry"):
            continue
        f = {local(c.tag): c for c in el}
        title = "".join((f["title"].itertext())).strip() if "title" in f else ""
        link = ""
        if "link" in f:
            link = (f["link"].text or "").strip() or f["link"].get("href", "")
        for c in el:
            if local(c.tag) == "link" and c.get("rel", "alternate") == "alternate" and c.get("href"):
                link = c.get("href")
        date = None
        for k in ("pubDate", "published", "updated", "date"):
            if k in f:
                date = parse_date(f[k].text)
                if date:
                    break
        if title and link.startswith("http"):
            title = re.sub(r"\s+", " ", html.unescape(title))
            title = re.sub(r"^(?:[^\w«\"(]+\s*)+", "", title)  # pastilles, émojis
            court = re.sub(r"^(?:Replay|Vidéo|VIDÉO|En direct|DIRECT|Live)\s*[-:–]\s*", "", title, flags=re.I)
            title = court if court == title else court[:1].upper() + court[1:]  # sans « En direct : », la suite reprend une majuscule
            yield {"title": title, "link": link, "date": date}


# Expressions courantes dont un mot tromperait le tri (« espace aérien » n'est pas de l'espace, « état de santé » n'est pas de la science).
FAUX_AMIS = re.compile(r"espaces? (?:aeriens?|maritimes?|publics?|physiques?|schengen)|climat (?:politique|social|de tension|de peur|de confiance|des affaires)|etat de sante|ministere de la sante")

ARME = re.compile(r"(?:armes?|arsena(?:l|ux)|militarisation|dissuasion|ogives?|menace|essais?) nucleaires?")  # sujet militaire, pas d'énergie

# Un sujet de guerre va en Géopolitique, même s'il parle aussi d'électricité, d'économie ou de santé.
GUERRE = re.compile(r"\b(?:guerre en ukraine|guerre a gaza|gaza,? la guerre|morts a gaza|frappes? (?:russes?|israeliennes?|americaines?|ukrainiennes?|aeriennes?)|bombardements?|cessez-le-feu|assassin\w* (?:un |le )?scientifique)\b")


def classify(title: str, source: str):
    t = " " + ARME.sub("militaire", FAUX_AMIS.sub(" ", plain(title))) + " "
    has = lambda w: re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", t)
    if any(has(w) for w in EXCLUDE):
        return None
    if GUERRE.search(t):
        return "geopolitique"
    for rub, words in KEYWORDS:
        if any(has(w.strip()) for w in words.split(",")):
            return rub
    return SOURCE_DEFAULT.get(source)  # sans mot-clé : gardé seulement pour les flux spécialisés


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", plain(t)).strip()[:90]


FEED_STATUS: list = []  # santé des flux, pour le tableau de bord


def collect(old: dict) -> tuple[list, bool]:
    fresh = []
    ok = 0
    for feed in CFG["feeds"]:
        try:
            items = list(parse_feed(get(feed["url"])))
            ok += 1
        except Exception as e:  # un flux en panne ne bloque jamais la publication
            print(f"  ! {feed['name']}: {e.__class__.__name__}: {e}"[:200], file=sys.stderr)
            FEED_STATUS.append({"name": feed["name"], "ok": False, "n": 0})
            continue
        FEED_STATUS.append({"name": feed["name"], "ok": True, "n": len(items)})
        n = 0
        for it in items[:40]:
            rub = classify(it["title"], feed["name"])
            if not rub:
                continue
            d = it["date"] or NOW
            if d > NOW + dt.timedelta(hours=1) or NOW - d > dt.timedelta(days=3):
                continue
            fresh.append({"t": it["title"][:220], "u": it["link"], "s": feed["name"], "r": rub, "d": d.isoformat(timespec="minutes")})
            n += 1
        print(f"  {feed['name']}: {n} titres retenus")
    merged, seen_u, seen_t = [], set(), set()
    for it in sorted(fresh + old.get("items", []), key=lambda x: x["d"], reverse=True):
        k = norm_title(it["t"])
        if it["u"] in seen_u or k in seen_t:
            continue
        if NOW - dt.datetime.fromisoformat(it["d"]) > dt.timedelta(days=3):
            continue
        r = classify(it["t"], it["s"])  # réapplique le tri actuel aux titres archivés
        if not r:
            continue
        it["r"] = r
        seen_u.add(it["u"]); seen_t.add(k); merged.append(it)
    return merged[:200], ok > 0 and bool(fresh)


def ecb_rates(old: dict) -> dict:
    url = ("https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY+CHF+CNY.EUR.SP00.A"
           "?lastNObservations=1&format=csvdata")
    try:
        rows = list(csv.DictReader(io.StringIO(get(url).decode("utf-8"))))
        out = {r["CURRENCY"]: {"v": float(r["OBS_VALUE"]), "d": r["TIME_PERIOD"]} for r in rows if r.get("OBS_VALUE")}
        if out:
            print(f"  BCE : {len(out)} taux de change")
            return out
    except Exception as e:
        print(f"  ! BCE taux de change: {e}"[:200], file=sys.stderr)
    return old.get("fx", {})


# ---------- pages générées ----------
def num(v: float, dec=4) -> str:
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


def fx_table(fx: dict) -> str:
    if not fx:
        return '<p class="small">Taux de change de la BCE momentanément indisponibles.</p>'
    names = {"USD": "Dollar américain", "GBP": "Livre sterling", "JPY": "Yen japonais", "CHF": "Franc suisse", "CNY": "Yuan chinois"}
    rows = "".join(
        f'<tr><td>{names.get(k, k)}</td><td class="v">{num(fx[k]["v"], 2 if k == "JPY" else 4)}</td><td>{k} pour 1 €</td><td>{fr_date(dt.datetime.fromisoformat(fx[k]["d"] + "T16:00:00+01:00"))}</td></tr>'
        for k in ("USD", "GBP", "CHF", "JPY", "CNY") if k in fx)
    return (f'<table class="fx"><thead><tr><th>Devise</th><th>Taux</th><th>Unité</th><th>Date de référence</th></tr></thead><tbody>{rows}</tbody></table>'
            '<p class="small">Source : <a href="https://data.ecb.europa.eu/" rel="noopener" target="_blank">Banque centrale européenne</a>, taux de référence publiés vers 16 h (Paris) les jours ouvrés.</p>')


def item_html(it: dict, show_rub=False) -> str:
    d = dt.datetime.fromisoformat(it["d"])
    rub = RUBRICS[it["r"]]
    tag = f'<span style="color:{rub[1]}">{esc(rub[0])}</span> · ' if show_rub else ""
    return (f'<article><a href="{esc(it["u"])}" rel="noopener nofollow" target="_blank"><h3>{esc(it["t"])}</h3></a>'
            f'<p class="s">{tag}{esc(it["s"])} · {fr_date(d, hour=True)}</p></article>')


def page_fil(items: list, fx: dict, updated: str) -> str:
    recent = [i for i in items if NOW - dt.datetime.fromisoformat(i["d"]) <= dt.timedelta(hours=36)] or items[:60]
    cols = []
    for rid, (label, color) in RUBRICS.items():
        sel = [i for i in recent if i["r"] == rid][:10]
        if sel:
            cols.append(f'<section style="--rc:{color}"><h2><a href="#{rid}" style="color:inherit;text-decoration:none">{esc(label)}</a></h2>'
                        f'<div class="brv">{"".join(item_html(i) for i in sel)}</div></section>')
    body = "".join(cols) or '<p class="small">Aucune dépêche disponible pour le moment.</p>'
    return (f'<div class="view pg"><div class="wrap pgh"><p class="eyebrow">Le fil · {esc(updated)}</p><h1>Le fil du jour</h1>'
            '<p class="lede">Les titres des 36 dernières heures, classés par rubrique. '
            'Un titre vous intéresse ? Le lien mène à l\'article d\'origine.</p></div>'
            f'<div class="wrap"><h2 style="font-size:20px;margin:0 0 4px">Taux de change de référence</h2>{fx_table(fx)}</div>'
            f'<div class="wrap" style="padding-top:28px"><div class="fil-g">{body}</div>'
            '<p class="small" style="padding-bottom:60px">Tri automatique par mots-clés, sans sport, people ni faits divers. '
            'Meridio n\'a pas vérifié ces titres. <a href="#methode">Notre méthode</a> · <a href="rss.xml">Flux RSS</a></p>'
            + (f'<p style="padding-bottom:60px;margin-top:-40px">Ce fil vous est utile ? Meridio est gratuit et sans publicité. Vous pouvez '
               f'<a href="#soutenir">le soutenir</a> ou <a href="{esc(CFG["support"]["kofi"])}" rel="noopener" target="_blank">offrir un café sur Ko-fi</a>.</p>'
               if CFG.get("support", {}).get("kofi") else "") + '</div></div>')


def page_soutenir() -> str:
    s = CFG.get("support", {})
    who = CFG.get("bluesky_handle", "")

    def card(url, titre, texte, label):  # une formule n'apparaît que si son lien existe
        return (f'<div><h3>{titre}</h3><p>{texte}</p><a class="btn kofi" href="{esc(url)}" rel="noopener" target="_blank">{label}</a></div>') if url else ""
    cards = (card(s.get("kofi"), "Offrir un café", "Un don du montant de votre choix, sur Ko-fi. Pas de compte Meridio à créer.", "Donner sur Ko-fi")
             + card(s.get("guide") if CFG.get("editor", {}).get("name") else "", "Le guide en PDF", "L\'économie, enfin claire : 11 fiches illustrées, un quiz corrigé et un lexique.", "Voir le guide")
             + card(s.get("liberapay") or s.get("stripe_payment_link"), "Soutien mensuel", "Un petit montant chaque mois, résiliable à tout moment.", "Soutenir chaque mois")
             + card(s.get("premium_newsletter"), "Meridio+", "Une lettre approfondie chaque semaine.", "S\'abonner")
             + '<div><h3>Partager</h3><p>C\'est gratuit et c\'est ce qui aide le plus un jeune site. Envoyez Meridio à une personne que cela peut intéresser.</p>'
               f'<button class="btn" data-share="{esc(base_url())}" data-title="Meridio, l\'actualité du monde expliquée simplement" type="button">Partager Meridio</button></div>'
             + (f'<div><h3>Suivre</h3><p>Un post chaque matin sur Bluesky, avec les titres du jour ou une notion expliquée.</p>'
                f'<a class="btn" href="https://bsky.app/profile/{esc(who)}" rel="noopener" target="_blank">Suivre sur Bluesky</a></div>' if who else ""))
    return ('<div class="view pg legal"><div class="wrap pgh"><p class="eyebrow">Soutenir</p><h1>Soutenir Meridio</h1>'
            '<p class="lede">Meridio est gratuit, sans publicité et sans traceur. S\'il vous sert, un café aide à le faire vivre.</p></div>'
            f'<div class="wrap" style="padding-bottom:60px"><div class="cards3">{cards}</div>'
            '<section><h2>Ce qui reste gratuit</h2><p>La une, les articles, le fil du jour, les indicateurs, le dictionnaire et les fiches « Comprendre » restent '
            'gratuits. Vos dons aident à développer le site et à publier de nouveaux articles.</p></section>'
            '<section><h2>Paiements</h2><p>Les paiements sont traités directement par la plateforme choisie ; Meridio ne voit jamais vos données bancaires. '
            'Voir la page <a href="#confidentialite">Confidentialité</a>.</p></section></div></div>')


def page_audience() -> str:
    code = CFG.get("goatcounter_code", "").strip()
    if code:
        dash = f"https://{code}.goatcounter.com"
        inner = (f'<p class="lede">Meridio publie sa fréquentation en toute transparence. Les chiffres sont anonymes : ni cookie, ni adresse IP conservée.</p>'
                 f'<p><b id="gc-total" style="font-size:42px;font-family:var(--fd,inherit)">…</b> <span class="small">pages vues au total</span></p>'
                 f'<p><a class="btn" href="{dash}" rel="noopener" target="_blank">Ouvrir le tableau de bord complet →</a></p>'
                 '<p class="small">Pages les plus lues, provenance (moteurs de recherche, réseaux sociaux), pays, type d\'appareil, jour par jour.</p>')
    else:
        inner = ('<p class="lede">Le tableau de bord d\'audience sera visible ici dès que la mesure d\'audience anonyme sera activée '
                 '(identifiant GoatCounter à renseigner dans config.json).</p>')
    return (f'<div class="view pg legal"><div class="wrap pgh" data-gc="{esc(code)}"><p class="eyebrow">Transparence</p><h1>Audience du site</h1>{inner}</div>'
            '<div class="wrap" style="padding-bottom:60px"><section><h2>Comment c\'est mesuré</h2><p>Chaque page vue est comptée par GoatCounter, un service '
            'de statistiques respectueux de la vie privée, sans cookie et sans identifiant persistant. Vous pouvez refuser cette mesure depuis la page '
            '<a href="#confidentialite">Confidentialité</a>.</p></section></div></div>')


def editor_block() -> tuple[str, str]:
    e = CFG.get("editor", {})
    if e.get("name"):
        parts = [esc(e["name"])] + [esc(x) for x in (e.get("address"), ("SIREN " + e["siren"]) if e.get("siren") else "") if x]
        return " · ".join(parts), esc(e.get("publication_director") or e["name"])
    return ("Site édité par une personne physique à titre non professionnel. Conformément à l'article 6, III, 2° de la loi n° 2004-575 du "
            "21 juin 2004 pour la confiance dans l'économie numérique, l'éditeur a choisi de ne pas rendre publique son identité ; "
            "ses éléments d'identification ont été communiqués à l'hébergeur."), "L'éditeur du site"


def page_mentions() -> str:
    who, director = editor_block()
    return ('<div class="view pg legal"><div class="wrap pgh"><p class="eyebrow">Informations légales</p><h1>Mentions légales</h1></div>'
            '<div class="wrap" style="padding-bottom:60px">'
            f'<section><h2>Éditeur</h2><p>{who}</p><p>Contact : {contact_html()}.</p></section>'
            f'<section><h2>Directeur de la publication</h2><p>{director}.</p></section>'
            f'<section><h2>Hébergement</h2><p>{GITHUB_HOST}. Service GitHub Pages.</p></section>'
            '<section><h2>Propriété intellectuelle</h2><p>Les textes explicatifs, le logo et l\'identité Meridio sont protégés par le droit d\'auteur. '
            'Les informations d\'actualité proviennent des sources citées et liées ; leurs contenus restent la propriété de leurs éditeurs. '
            'Les photos d\'archive restent soumises à leur licence d\'origine, indiquée sous chaque image. Imagerie terrestre : NASA (domaine public).</p></section>'
            '<section><h2>Avertissement</h2><p>Les données financières sont fournies à titre pédagogique, avec un différé, et ne constituent ni un conseil '
            'en investissement ni une incitation à acheter ou vendre un instrument financier.</p></section>'
            '<section><h2>Signaler un contenu</h2><p>Pour signaler une erreur ou un contenu illicite, écrivez via ' + contact_html() + '. '
            'Chaque signalement est examiné et, si nécessaire, le contenu est corrigé ou retiré.</p></section></div></div>')


def page_confidentialite(updated_day: str) -> str:
    code = CFG.get("goatcounter_code", "").strip()
    s = CFG.get("support", {})
    pay = any(s.values())
    who, _ = editor_block()
    resp = esc(CFG["editor"]["name"]) if CFG.get("editor", {}).get("name") else "L'éditeur du site (voir les mentions légales)"
    audience = ('<section><h2>Mesure d\'audience</h2><p>Meridio utilise <a href="https://www.goatcounter.com/help/privacy" rel="noopener" target="_blank">GoatCounter</a> '
                'pour compter les pages vues. Aucun cookie n\'est déposé et aucune adresse IP n\'est conservée. Sont enregistrés : la page consultée, les clics vers Ko-fi, le site '
                'de provenance, la taille d\'écran, le type de navigateur et de système, et le pays (déduit de l\'adresse IP, qui est ensuite effacée). '
                'Ces statistiques anonymes et agrégées servent uniquement à savoir quels contenus sont lus ; elles relèvent de l\'exemption de consentement '
                'prévue par la CNIL pour la mesure d\'audience strictement nécessaire. Vous pouvez néanmoins la refuser :</p>'
                '<p><button class="btn" id="gc-optout" type="button">Refuser la mesure d\'audience</button> <span class="small" id="gc-state"></span></p></section>'
                ) if code else ('<section><h2>Mesure d\'audience</h2><p>Aucune mesure d\'audience n\'est active pour le moment. Si elle est activée, elle reposera '
                                'sur un outil sans cookie et sans conservation d\'adresse IP, et cette page sera mise à jour.</p></section>')
    paiement = ('<section><h2>Dons et abonnements</h2><p>Si vous soutenez Meridio, le paiement est traité par la plateforme choisie (Ko-fi, Liberapay ou Stripe), '
                'selon sa propre politique de confidentialité. Meridio reçoit uniquement votre nom ou pseudonyme, votre adresse e-mail et le montant, afin de '
                'vous remercier et de gérer votre éventuel abonnement. Ces données sont conservées le temps de la relation, puis jusqu\'à 10 ans pour les '
                'pièces comptables (obligation légale). Base légale : exécution du contrat.</p></section>') if pay else ""
    return ('<div class="view pg legal"><div class="wrap pgh"><p class="eyebrow">Vos données</p><h1>Confidentialité et cookies</h1>'
            '<p class="lede">Le minimum de données, pour le maximum d\'utilité. Pas de compte, pas de publicité, pas de cookie de suivi, aucune revente.</p></div>'
            '<div class="wrap" style="padding-bottom:60px">'
            f'<section><h2>Responsable du traitement</h2><p>{resp}. Contact : {contact_html()}.</p></section>'
            '<section><h2>Ce que vous pouvez lire sans rien donner</h2><p>Tout le site se consulte sans inscription. Meridio ne vous demande aucune donnée personnelle.</p></section>'
            '<section><h2>Journaux techniques de l\'hébergeur</h2><p>Comme tout site web, la consultation transmet votre adresse IP à l\'hébergeur, GitHub Pages, '
            'qui l\'enregistre dans ses journaux de sécurité. Base légale : intérêt légitime (sécurité et fonctionnement du service). GitHub, situé aux États-Unis, '
            'est certifié au titre du cadre de protection des données UE–États-Unis (Data Privacy Framework). Voir la '
            '<a href="https://docs.github.com/fr/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener" target="_blank">déclaration de confidentialité de GitHub</a>.</p></section>'
            + audience +
            '<section><h2>Cookies et stockage local</h2><p>Meridio ne dépose aucun cookie. Seule exception : si vous refusez la mesure d\'audience, ce choix est '
            'mémorisé dans le stockage local de votre navigateur (clé « skipgc »), sans aucune autre information. Aucune police, aucun script ni aucune image '
            'n\'est chargé depuis un service tiers, en dehors de l\'outil de mesure d\'audience décrit ci-dessus.</p></section>'
            + paiement +
            '<section><h2>Liens externes</h2><p>Les articles renvoient vers leurs sources. En cliquant, vous quittez Meridio : le site visité applique sa propre politique.</p></section>'
            f'<section><h2>Vos droits</h2><p>Vous disposez des droits d\'accès, de rectification, d\'effacement, de limitation, d\'opposition et de portabilité '
            f'(articles 15 à 21 du RGPD). Pour les exercer : {contact_html()}. Vous pouvez aussi adresser une réclamation à la CNIL '
            '(<a href="https://www.cnil.fr/fr/plaintes" rel="noopener" target="_blank">cnil.fr/plaintes</a>).</p></section>'
            f'<section><h2>Mise à jour</h2><p>Politique mise à jour le {esc(updated_day)}.</p></section></div></div>')


def page_cgu() -> str:
    who, _ = editor_block()
    return ('<div class="view pg legal"><div class="wrap pgh"><p class="eyebrow">Informations légales</p><h1>Conditions d\'utilisation</h1></div>'
            '<div class="wrap" style="padding-bottom:60px">'
            '<section><h2>Objet</h2><p>Les présentes conditions encadrent l\'utilisation du site Meridio, service d\'information gratuit et accessible sans inscription. '
            'Naviguer sur le site vaut acceptation de ces conditions.</p></section>'
            '<section><h2>Nature des contenus</h2><p>Les contenus sont fournis à titre informatif et pédagogique. Ils ne constituent ni un conseil financier, '
            'ni un conseil juridique, ni une recommandation d\'investissement. Le fil du jour reprend des titres publiés par des tiers, sans vérification '
            'individuelle par Meridio : seule la source d\'origine fait foi.</p></section>'
            '<section><h2>Propriété intellectuelle</h2><p>Les textes publiés par Meridio peuvent être cités brièvement avec mention de la source et un lien vers '
            'l\'article. Toute reproduction intégrale nécessite une autorisation. Les photos restent soumises à leur licence d\'origine, et les contenus des '
            'sources citées appartiennent à leurs éditeurs.</p></section>'
            '<section><h2>Responsabilité</h2><p>Meridio s\'efforce de publier des informations exactes et datées, et corrige les erreurs signalées. Il ne peut être '
            'tenu responsable de l\'usage fait des informations, ni du contenu des sites tiers vers lesquels il renvoie. Le site peut être interrompu pour maintenance.</p></section>'
            f'<section><h2>Signalement</h2><p>Erreur, contenu illicite ou demande de retrait : {contact_html()}.</p></section>'
            '<section><h2>Modification</h2><p>Ces conditions peuvent évoluer ; la version en ligne est celle qui s\'applique.</p></section>'
            '<section><h2>Droit applicable</h2><p>Les présentes conditions sont soumises au droit français. En cas de litige, une solution amiable sera recherchée '
            'avant toute action devant les tribunaux français compétents.</p></section></div></div>')


PAGE_404 = ('<div class="wrap pgh" style="min-height:50vh"><p class="eyebrow">Erreur 404</p><h1>Cette page n\'existe pas</h1>'
            '<p class="lede">Le lien est peut-être ancien ou mal recopié.</p><p><a class="btn" href="./">Retour à la une</a> '
            '<a class="btn" href="./#fil">Le fil du jour</a></p></div>')


# ---------- corrections des pages existantes ----------
def patch_existing(P: dict, items: list, updated: str):
    une = P["une"]["h"]
    une = re.sub(r'(<section aria-label="Meridio" class="intro"><div class="copy"><p class="eyebrow">).*?(</p>)',
                 lambda m: m.group(1) + esc(fr_date(NOW, long=True)) + " · le monde, expliqué" + m.group(2), une, count=1)
    P["une"]["h"] = une
    if "indicateurs" in P:
        P["indicateurs"]["h"] = re.sub(r'<p class="notice">.*?</p>',
            '<p class="notice">Taux de change, taux directeurs, Brent et taux américain à 10 ans : relevés automatiquement chaque jour auprès de sources publiques. '
            'Les autres chiffres proviennent de l\'édition du 15 déc. 2026, avec leur date d\'origine : '
            'une valeur datée n\'est jamais présentée comme une donnée du jour.</p>', P["indicateurs"]["h"], count=1, flags=re.S)
    for k in ("methode", "charte"):
        if k in P:
            h = P[k]["h"]
            h = h.replace("Toutes les 15 minutes, Meridio interroge", "Chaque matin, Meridio interroge")
            h = h.replace("Seuls le titre, le résumé fourni par la source et le lien sont conservés.", "Seuls le titre, la date et le lien sont conservés.")
            P[k]["h"] = h
    for k, v in P.items():
        v["h"] = v["h"].replace("contact@example.com", re.sub(r"<[^>]+>", "", contact_html()))


# ---------- rendu HTML ----------
def text_of(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def describe(pid: str, h: str) -> str:
    for cls in ("chapo", "lede", "prom", "def"):
        m = re.search(rf'class="{cls}"[^>]*>(.*?)</p>', h, re.S)
        if m and len(text_of(m.group(1))) > 30:
            return text_of(m.group(1))[:200]
    t = text_of(h)
    return (t[:197] + "…") if len(t) > 200 else t or "Meridio explique l'actualité internationale : géopolitique, économie, marchés, énergie, technologie."


ART_IMG: dict = {}  # illustration des articles hebdomadaires


def og_image(pid: str) -> str:
    if pid in ART_IMG:
        return ART_IMG[pid]
    slug = pid[2:] if pid.startswith("a-") else ""
    for p in (f"img/photos/{slug}.jpg", f"img/orb/{slug}.jpg"):
        if slug and (SITE / p).exists():
            return p
    return f"img/og/{pid}.jpg" if (SITE / f"img/og/{pid}.jpg").exists() else "img/og/une.jpg"


def file_of(pid: str) -> str:
    return "index.html" if pid == "une" else f"{pid}.html"


def article_date(h: str):
    m = re.search(r"Publié le <b>(\d{1,2}) ([a-zéû.]+) (\d{4})(?:, (\d{1,2}) h (\d{2}))?", h)
    if not m or m.group(2) not in MONTHS:
        return None
    return dt.datetime(int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1)), int(m.group(4) or 12), int(m.group(5) or 0), tzinfo=PARIS)


def csp(importmap: str, gc: bool) -> str:
    h = base64.b64encode(hashlib.sha256(importmap.encode()).digest()).decode()
    ext_s = " https://gc.zgo.at" if gc else ""
    ext_c = " https://*.goatcounter.com" if gc else ""
    return (f"default-src 'self'; script-src 'self' 'sha256-{h}'{ext_s}; style-src 'self' 'unsafe-inline'; img-src 'self' data:{ext_c}; "
            f"font-src 'self' data:; connect-src 'self'{ext_c}; object-src 'none'; base-uri 'self'; form-action 'self'; upgrade-insecure-requests")


def render(shell: str, pid: str, page: dict, edition: str, base: str) -> str:
    gc = CFG.get("goatcounter_code", "").strip()
    importmap = re.search(r'<script type="importmap">(.*?)</script>', shell, re.S).group(1)
    title = page.get("t") or "Meridio"
    desc = page.get("d") or describe(pid, page["h"])
    canon = base + ("" if pid == "une" else file_of(pid)) if base else ""
    img = (base + og_image(pid)) if base else og_image(pid)
    jsonld = ""
    if pid.startswith("a-"):
        d = article_date(page["h"])
        data = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": title.split(" · ")[0][:110], "description": desc,
                "image": [img], "inLanguage": "fr", "author": {"@type": "Organization", "name": "Meridio", "url": base},
                "publisher": {"@type": "Organization", "name": "Meridio"}}
        if d:
            data["datePublished"] = d.isoformat()
        if canon:
            data["mainEntityOfPage"] = canon
        jsonld = '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    elif pid == "une":
        data = {"@context": "https://schema.org", "@type": "WebSite", "name": "Meridio", "description": desc, "inLanguage": "fr"}
        if base:
            data["url"] = base
        jsonld = '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"
    jsonld += croissance.breadcrumb(pid, title, page.get("rub") or ("outil" if page.get("outil") else None), base)
    analytics = ""
    if gc:
        analytics = (f'<script src="gc-init.js"></script>\n<script data-goatcounter="https://{esc(gc)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>')
    out = shell
    rep = {"{{TITLE}}": esc(title), "{{DESC}}": esc(desc), "{{CSP}}": csp(importmap, bool(gc)), "{{CANONICAL}}": esc(canon),
           "{{OGTYPE}}": "article" if pid.startswith("a-") else "website", "{{OGIMAGE}}": esc(img), "{{JSONLD}}": jsonld,
           "{{ID}}": esc(pid), "{{EDITION}}": esc(edition), "{{ANALYTICS}}": analytics, "{{MAIN}}": page["h"]}
    for k, v in rep.items():
        out = out.replace(k, v)
    verif = ""
    if CFG.get("google_site_verification"):
        verif += f'<meta name="google-site-verification" content="{esc(CFG["google_site_verification"])}">\n'
    if CFG.get("bing_site_verification"):
        verif += f'<meta name="msvalidate.01" content="{esc(CFG["bing_site_verification"])}">\n'
    out = out.replace("</head>", verif + "</head>", 1)
    if not canon:
        out = out.replace('<link rel="canonical" href="">\n', "").replace('<meta property="og:url" content="">\n', "")
    return out


def rss(P: dict, items: list, base: str, updated_dt: dt.datetime) -> str:
    link = base or "./"
    entries = []
    fil_url = (base + "fil.html") if base else "fil.html"
    entries.append((updated_dt, f"Le fil du {fr_date(updated_dt)}", fil_url,
                    "Les titres du jour sélectionnés par Meridio : " + " · ".join(i["t"] for i in items[:8])))
    for pid, p in P.items():
        if pid.startswith("a-"):
            d = article_date(p["h"]) or updated_dt
            entries.append((d, p["t"].split(" · ")[0], (base + file_of(pid)) if base else file_of(pid), describe(pid, p["h"])))
    entries.sort(key=lambda e: e[0], reverse=True)
    xs = "".join(f"<item><title>{esc(t)}</title><link>{esc(u)}</link><guid isPermaLink=\"true\">{esc(u)}</guid>"
                 f"<pubDate>{email.utils.format_datetime(d.astimezone(dt.timezone.utc))}</pubDate><description>{esc(s)}</description></item>"
                 for d, t, u, s in entries[:50])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Meridio · Le monde, en clair</title>'
            f"<link>{esc(link)}</link><description>L'actualité internationale expliquée : géopolitique, économie, marchés, énergie.</description>"
            f"<language>fr</language><lastBuildDate>{email.utils.format_datetime(NOW)}</lastBuildDate>{xs}</channel></rss>\n")


# ---------- principal ----------
def main():
    DATA.mkdir(exist_ok=True)
    store_p = DATA / "fil.json"
    old = json.loads(store_p.read_text(encoding="utf-8")) if store_p.exists() else {}
    if OFFLINE:
        items, fresh, fx, rates = old.get("items", []), False, old.get("fx", {}), old.get("rates", {})
    else:
        print("Collecte des flux…")
        items, fresh = collect(old)
        fx = ecb_rates(old)
        ser_p = DATA / "series.json"  # courbes des posts « chiffre du jour »
        series = json.loads(ser_p.read_text(encoding="utf-8")) if ser_p.exists() else {}
        rates = fraicheur.fetch_rates(get, old.get("rates", {}), series)
        ser_p.write_text(json.dumps(series, separators=(",", ":")), encoding="utf-8")
    updated_iso = NOW.isoformat(timespec="minutes") if fresh else old.get("updated")
    store_p.write_text(json.dumps({"updated": updated_iso, "items": items, "fx": fx, "rates": rates}, ensure_ascii=False, indent=1), encoding="utf-8")
    updated_dt = dt.datetime.fromisoformat(updated_iso) if updated_iso else NOW
    updated = fr_date(updated_dt, hour=True) if updated_iso else "en attente de la première collecte"
    edition = f"Fil actualisé le {updated} (Paris)" if updated_iso else "Fil : première collecte demain matin"

    P = json.loads((SITE / "pages.json").read_text(encoding="utf-8"))
    patch_existing(P, items, updated)
    ART_IMG.update(articles.apply(P, RUBRICS, contact_html()))
    fraicheur.apply(P, items, RUBRICS, fr_date, updated, NOW, rates, fx, NOW.astimezone(PARIS).date())
    P["fil"] = {"t": "Le fil du jour · Meridio", "h": page_fil(items, fx, updated)}
    P["soutenir"] = {"t": "Soutenir Meridio · Meridio", "h": page_soutenir()}
    P["audience"] = {"t": "Audience du site · Meridio", "h": page_audience()}
    P["mentions-legales"] = {"t": "Mentions légales · Meridio", "h": page_mentions()}
    P["confidentialite"] = {"t": "Confidentialité et cookies · Meridio", "h": page_confidentialite(fr_date(NOW))}
    P["cgu"] = {"t": "Conditions d'utilisation · Meridio", "h": page_cgu()}
    P["introuvable"] = {"t": "Page introuvable · Meridio", "h": PAGE_404}
    base = base_url()
    ser_p = DATA / "series.json"
    outils.apply(P, rates, fx, json.loads(ser_p.read_text(encoding="utf-8")) if ser_p.exists() else {}, base)
    relief.apply(P)
    croissance.apply(P, CFG, base, RUBRICS)

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SITE, DIST, ignore=shutil.ignore_patterns("shell.html", "pages.json"))
    shell = croissance.links(fraicheur.patch_ticker((SITE / "shell.html").read_text(encoding="utf-8"), fraicheur.indicators(rates, fx)), set(P))
    (DIST / "pages.json").write_text(json.dumps({k: {"t": v["t"], "h": v["h"]} for k, v in P.items()}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for pid, page in P.items():
        name = "404.html" if pid == "introuvable" else file_of(pid)
        out = render(shell, pid, page, edition, base)
        if pid == "introuvable":  # la 404 peut être servie depuis n'importe quel dossier
            out = out.replace("<head>", f'<head>\n<base href="{esc(base)}">' if base else "<head>", 1).replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex">')
        (DIST / name).write_text(out, encoding="utf-8")

    (DIST / "gc-init.js").write_text(
        "window.goatcounter = { path: function () { return location.pathname + location.hash; } };\n"
        "// clic vers Ko-fi : événement GoatCounter anonyme, sans cookie\n"
        "document.addEventListener('click', function (e) {\n"
        "  var a = e.target.closest && e.target.closest('a[href*=\"ko-fi.com\"]');\n"
        "  if (a && window.goatcounter && window.goatcounter.count) {\n"
        "    window.goatcounter.count({ path: 'clic-kofi', title: 'Clic vers Ko-fi', event: true });\n"
        "  }\n"
        "  var s = e.target.closest && e.target.closest('[data-share],[data-sh]');\n"
        "  if (s && window.goatcounter && window.goatcounter.count) {\n"
        "    window.goatcounter.count({ path: 'clic-partage', title: 'Clic sur un bouton de partage', event: true });\n"
        "  }\n"
        "}, true);\n", encoding="utf-8")
    today = NOW.date().isoformat()
    urls = [pid for pid in P if pid != "introuvable"]
    daily = {"une", "fil", "indicateurs", "convertisseur-euro", "prix-petrole", *RUBRICS}
    if base:
        sm = "".join(f"<url><loc>{esc(base + ('' if p == 'une' else file_of(p)))}</loc><lastmod>{today if p in daily else max('2026-12-15', (article_date(P[p]['h']) or NOW).date().isoformat()) if p.startswith('a-') else '2026-12-24'}</lastmod>"
                     f"<changefreq>{'daily' if p in daily else 'monthly'}</changefreq></url>" for p in urls)
        (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + sm + "</urlset>\n", encoding="utf-8")
        (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n", encoding="utf-8")
    else:
        (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    (DIST / "rss.xml").write_text(rss(P, items, base, updated_dt), encoding="utf-8")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    if CFG.get("custom_domain"):
        (DIST / "CNAME").write_text(CFG["custom_domain"].strip() + "\n", encoding="utf-8")
    if CFG.get("indexnow_key"):
        (DIST / f"{CFG['indexnow_key']}.txt").write_text(CFG["indexnow_key"], encoding="utf-8")
        (DIST / "indexnow-urls.json").write_text(json.dumps([base + ("" if p == "une" else file_of(p)) for p in urls] if base else []), encoding="utf-8")
    wk = DIST / ".well-known"
    wk.mkdir(exist_ok=True)
    contact = CFG.get("contact_email") and f"mailto:{CFG['contact_email']}" or (repo_url() + "/security/advisories/new" if repo_url() else "")
    if contact:
        exp = (NOW + dt.timedelta(days=180)).strftime("%Y-%m-%dT00:00:00Z")
        (wk / "security.txt").write_text(f"Contact: {contact}\nExpires: {exp}\nPreferred-Languages: fr, en\n", encoding="utf-8")
    import dashboard
    if not OFFLINE:
        import bluesky
        bluesky.update_stats(CFG)
    dashboard.run(root=ROOT, dist=DIST, cfg=CFG, items=items, feeds=FEED_STATUS, rubrics=RUBRICS, now=NOW, fr_date=fr_date)
    print(f"OK : {len(P)} pages, {len(items)} titres dans le fil, édition « {edition} », adresse : {base or '(relative)'}")


if __name__ == "__main__":
    main()
