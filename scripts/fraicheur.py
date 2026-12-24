"""Ce qui doit être du jour sur le site : « À la une », derniers titres par rubrique, repères chiffrés, agenda.

Les articles de fond ne sont ni modifiés ni redatés : ils sont présentés comme des dossiers, avec leur date d'origine.
Seuls le titre, la source, la date et le lien des dépêches sont repris. Aucune photo de média, aucun texte inventé.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import io
import math
import re
import sys
from collections import Counter

import bluesky as B

ROOT_WORDS = set("apres avant dans pour avec sans sous entre leur leurs cette ceux plus moins mais comme quand etre sont fait faire deux "
                 "trois selon face vers chez nouveau nouvelle nouvelles nouveaux contre direct video tout tous toute encore depuis "
                 "pourquoi comment pays lundi mardi mercredi jeudi vendredi samedi dimanche elle elles nous vous dont lors".split())
NOT_NEWS = re.compile(r"/idees/|/podcasts?/|/live/|/blog/|/%C3%A9missions/|/emissions/", re.I)
LABEL_OUT = re.compile(r"^(?:video|en direct|direct|podcast|entretien|tribune|editorial)\b", re.I)
esc = lambda s: html.escape(str(s or ""), quote=True)


# ---------- choix des titres ----------
def _when(it):
    return dt.datetime.fromisoformat(it["d"])


def _tokens(t: str) -> set:
    return {w[:6] for w in re.findall(r"[a-z0-9]+", B.plain(t)) if len(w) > 3 and w not in ROOT_WORDS}


class Titles:
    """Dépêches en français, avec une mesure de ressemblance entre titres (mots rares en commun)."""

    def __init__(self, items: list, now: dt.datetime):
        self.now = now
        self.items = [i for i in items if i["s"] not in B.ENGLISH_SOURCES and not NOT_NEWS.search(i["u"]) and not LABEL_OUT.match(B.plain(i["t"]))]
        self.tok = {i["u"]: _tokens(i["t"]) for i in self.items}
        self.df = Counter(w for t in self.tok.values() for w in t)

    def _w(self, words) -> float:
        n = len(self.items) + 1
        return sum(math.log(n / self.df[w]) for w in words)

    def sim(self, a, b) -> float:
        ta, tb = self.tok[a["u"]], self.tok[b["u"]]
        common = ta & tb
        if len(common) < 2:
            return 0.0
        return self._w(common) / math.sqrt(self._w(ta) * self._w(tb) or 1)

    def age(self, it) -> float:
        return (self.now - _when(it)).total_seconds() / 3600

    def lead(self):
        """Sujet repris par le plus de médias différents ces dernières 24 h, à fraîcheur comparable ; léger recul des rubriques Sciences et Société."""
        pool = [i for i in self.items if self.age(i) <= 24] or self.items[:40]
        best = None
        for it in pool:
            near = sorted((o for o in pool if o is not it and self.sim(it, o) >= 0.3), key=lambda o: -self.sim(it, o))
            media = {B.short_source(o["s"]) for o in near} | {B.short_source(it["s"])}
            score = len(media) + 0.1 * min(len(near), 8) - 0.05 * self.age(it) - (0.8 if it["r"] in ("sciences", "societe") else 0)
            if best is None or score > best[0]:
                best = (score, it, near)
        if not best:
            return None, []
        group = [best[1]] + best[2]
        head = max(group, key=_when)  # titre le plus récent du sujet
        related, seen = [], {B.short_source(head["s"])}
        for o in group:
            if B.short_source(o["s"]) not in seen:
                seen.add(B.short_source(o["s"]))
                related.append(o)
        return head, related[:3]

    def pick(self, rubric: str, n: int, taken: list, hours=72) -> list:
        out = []
        for it in sorted(self.items, key=_when, reverse=True):
            if it["r"] == rubric and self.age(it) <= hours and all(it is not o and self.sim(it, o) < 0.25 for o in taken + out):
                out.append(it)
                if len(out) == n:
                    break
        return out


def _ext(it, cls=""):
    return f'<a{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} href="{esc(it["u"])}" rel="noopener nofollow" target="_blank">'


def section_une(items, rubrics, fr_date, updated, now) -> str:
    T = Titles(items, now)
    lead, related = T.lead()
    if not lead:
        return ""
    label, color = rubrics[lead["r"]]
    rel = "".join(f'<li>{_ext(o)}{esc(o["t"])}</a> <span>{esc(o["s"])}</span></li>' for o in related)
    head = (f'<article class="jl" style="--rc:{color}"><p class="kick"><a class="rubtag" href="#{lead["r"]}">{esc(label)}</a></p>'
            f'<h3>{_ext(lead)}{esc(lead["t"])}</a></h3><p class="s">{esc(lead["s"])} · {fr_date(_when(lead), hour=True)}</p>'
            + (f'<p class="lab">Sur le même sujet</p><ul>{rel}</ul>' if rel else "") + '</article>')
    cards, taken = [], [lead] + related
    for rid, (lab, col) in rubrics.items():
        for it in T.pick(rid, 1, taken):
            taken.append(it)
            cards.append((lab, col, rid, it))
    grid = "".join(f'<article style="--rc:{c}"><p class="kick"><a class="rubtag" href="#{rid}">{esc(l)}</a></p>'
                   f'<h3>{_ext(it)}{esc(it["t"])}</a></h3><p class="s">{esc(it["s"])} · {fr_date(_when(it), hour=True)}</p></article>'
                   for l, c, rid, it in cards)
    return ('<section aria-labelledby="alu" class="sec" id="a-la-une"><div class="wrap">'
            f'<div class="sech"><h2 id="alu">À la une aujourd\'hui</h2><span class="small">Actualisé le {esc(updated)}</span></div>'
            f'<div class="jour">{head}<div class="jg">{grid}</div></div>'
            '<p class="jf"><a class="btn" href="#fil">Tout le fil du jour →</a> <span class="small">Sélection automatique. Le titre principal est '
            'l\'un des sujets les plus repris par les médias suivis. Chaque lien ouvre l\'article de la source.</span></p></div></section>')


def section_rubrique(items, rid, rubrics, fr_date, now) -> str:
    T = Titles(items, now)
    sel = T.pick(rid, 6, [])
    if not sel:
        return ""
    arts = "".join(f'<article><h3>{_ext(i)}{esc(i["t"])}</a></h3><p class="s">{esc(i["s"])} · {fr_date(_when(i), hour=True)}</p></article>' for i in sel)
    return (f'<div class="wrap" style="padding-top:30px"><h2 style="font-size:24px;margin:0 0 18px">Les derniers titres</h2>'
            f'<div class="jg j3" style="--rc:{rubrics[rid][1]}">{arts}</div></div>')


# ---------- repères chiffrés ----------
def fetch_rates(get, old: dict, series: dict | None = None) -> dict:
    """Séries publiques sans clé. Une série en panne garde sa dernière valeur connue, toujours datée."""
    out = dict(old or {})
    for key, sid in (("bce", "ECBDFR"), ("fed_haut", "DFEDTARU"), ("fed_bas", "DFEDTARL"), ("brent", "DCOILBRENTEU"), ("us10", "DGS10")):
        try:
            start = (dt.date.today() - dt.timedelta(days=400)).isoformat()
            raw = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}").decode("utf-8")
            rows = [(r[0], float(r[1])) for r in list(csv.reader(io.StringIO(raw)))[1:] if len(r) > 1 and r[1] not in ("", ".")]
            out[key] = _last_change(rows)
            if series is not None and key in ("brent", "us10"):
                series[key] = [list(r) for r in sorted(rows)[-130:]]
        except Exception as e:
            print(f"  ! {sid} : {e}"[:200], file=sys.stderr)
    if series is not None:
        try:
            url = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=130&format=csvdata"
            rows = [(r["TIME_PERIOD"], float(r["OBS_VALUE"])) for r in csv.DictReader(io.StringIO(get(url).decode("utf-8"))) if r.get("OBS_VALUE")]
            if rows:
                series["usd"] = [list(r) for r in sorted(rows)]
        except Exception as e:
            print(f"  ! série euro/dollar : {e}"[:200], file=sys.stderr)
    print("  Repères : " + ", ".join(f"{k} {v['v']} ({v['d']})" for k, v in out.items()))
    return out


def _last_change(rows: list) -> dict:
    rows = sorted(rows)
    d, v = rows[-1]
    since = d
    for day, val in reversed(rows):
        if val != v:
            break
        since = day
    return {"v": v, "d": d, "since": since}


MONTHS = B.MONTHS


def _day(iso: str, year=True) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day}{'er' if d.day == 1 else ''} {MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")


def _n(v: float, dec: int) -> str:
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


EDITION = "2026-12-15"  # date des valeurs saisies à la main dans pages.json
QUOTES = {"Or", "CAC 40", "S&P 500", "Nasdaq Composite", "Indice dollar (DXY)", "Indice dollar"}  # cours sans source gratuite et libre
FRED = '<a href="https://fred.stlouisfed.org/series/{}" rel="noopener" target="_blank">{}</a>'


def indicators(rates: dict, fx: dict) -> dict:
    """Valeurs actualisées : libellé -> (valeur, unité, période, source html)."""
    out = {}
    if "bce" in rates:
        r = rates["bce"]
        out["Taux de dépôt BCE"] = (_n(r["v"], 2), "%", "depuis le " + _day(r["since"]), FRED.format("ECBDFR", "BCE, via FRED"))
    if "fed_haut" in rates and "fed_bas" in rates and rates["fed_haut"]["v"] > rates["fed_bas"]["v"]:
        lo, hi = (_n(rates[k]["v"], 2).rstrip("0").rstrip(",") for k in ("fed_bas", "fed_haut"))
        out["Taux de la Fed"] = (f"{lo}-{hi}", "%", "depuis le " + _day(rates["fed_haut"]["since"]), FRED.format("DFEDTARU", "Fed, via FRED"))
    if rates.get("brent", {}).get("d", "") >= EDITION:
        out["Pétrole Brent"] = (_n(rates["brent"]["v"], 2), "$ / baril", _day(rates["brent"]["d"]), FRED.format("DCOILBRENTEU", "EIA, via FRED"))
    if rates.get("us10", {}).get("d", "") >= EDITION:
        out["Taux à 10 ans américain"] = (_n(rates["us10"]["v"], 2), "%", _day(rates["us10"]["d"]), FRED.format("DGS10", "Fed, via FRED"))
    ecb = '<a href="https://data.ecb.europa.eu/" rel="noopener" target="_blank">BCE</a>'
    for cur, lab, unit, dec in (("USD", "Euro / dollar", "$ pour 1 €", 4), ("GBP", "Euro / livre", "£ pour 1 €", 4),
                                ("CHF", "Euro / franc suisse", "CHF pour 1 €", 4), ("JPY", "Euro / yen", "¥ pour 1 €", 2)):
        if cur in fx:
            out[lab] = (_n(fx[cur]["v"], dec), unit, _day(fx[cur]["d"]), ecb)
    return out


def _tile(lab, x):
    return (f'<div class="num"><span class="l">{esc(lab)}</span><span class="v">{x[0]}</span><span class="u">{esc(x[1])}</span>'
            f'<span class="s">{esc(x[2])} · {x[3]}</span></div>')


def patch_tiles(h: str, ind: dict) -> str:
    m = re.search(r'(<div class="nums rv">)(.*?)(</div></div></section>)', h, re.S)
    if not m or not ind:
        return h
    tiles, seen = [], set()
    for t in re.findall(r'<div class="num">.*?</div>', m.group(2), re.S):
        lab = html.unescape(re.search(r'class="l">(.*?)</span>', t).group(1))
        if lab in QUOTES:
            continue  # valeur du 14 décembre : reste consultable, datée, dans « Indicateurs »
        seen.add(lab)
        tiles.append(_tile(lab, ind[lab]) if lab in ind else re.sub(r"<br/>Décision le 17 déc\.", "", t))
    tiles += [_tile(k, v) for k, v in ind.items() if k not in seen]
    return h[:m.start()] + m.group(1) + "".join(tiles) + m.group(3) + h[m.end():]


def refresh_tiles(h: str, ind: dict) -> str:
    """Repères des pages de rubrique : mêmes valeurs que sur la une ; les autres restent datées."""
    def sub(m):
        lab = html.unescape(m.group(1))
        return _tile(lab, ind[lab]) if lab in ind else m.group(0).replace("<br/>Décision le 17 déc.", "")
    return re.sub(r'<div class="num"><span class="l">([^<]*)</span>.*?</div>', sub, h, flags=re.S)


def patch_table(h: str, ind: dict) -> str:
    seen = set()

    def row(lab, x):
        return f'<tr><td>{esc(lab)}</td><td class="v">{x[0]}</td><td>{esc(x[1])}</td><td>{esc(x[2])}</td><td>{x[3]}</td></tr>'

    def sub(m):
        lab = html.unescape(m.group(1))
        seen.add(lab)
        return row(lab, ind[lab]) if lab in ind else m.group(0).replace('<br/><span class="small">Décision le 17 déc.</span>', "")
    h = re.sub(r"<tr><td>([^<]*)</td>.*?</tr>", sub, h, flags=re.S)
    return h.replace("</tbody>", "".join(row(k, v) for k, v in ind.items() if k not in seen) + "</tbody>", 1)


def patch_ticker(shell: str, ind: dict) -> str:
    m = re.search(r'(<span class="lbl">Repères</span>)(.*?)(<a class="all")', shell, re.S)
    if not m or not ind:
        return shell

    def link(lab, x):
        src = re.sub(r"<[^>]+>", "", x[3])
        when = re.sub(r" 20\d\d$", "", x[2])
        unit = " %" if x[1] == "%" else ""
        return (f'<a href="#indicateurs" title="{esc(lab)} : {x[0]} {esc(x[1])}, {esc(x[2])}. Source : {esc(src)}"><span>{esc(lab)}</span>'
                f'<b>{x[0]}{unit}</b><span class="when">{esc(when)}</span></a>')
    out, seen = [], set()
    for a in re.findall(r"<a .*?</a>", m.group(2), re.S):
        lab = html.unescape(re.search(r"<span>(.*?)</span>", a).group(1))
        if lab in QUOTES:
            continue
        seen.add(lab)
        out.append(link(lab, ind[lab]) if lab in ind else a)
    out += [link(k, v) for k, v in ind.items() if k not in seen]
    return shell[:m.end(1)] + "".join(out) + shell[m.start(3):]


# ---------- agenda ----------
def _agenda_end(label: str):
    """Dernier jour d'un rendez-vous (« 24-26 déc. », « 1er janv. 2027 »). Sans année : celle de l'édition."""
    m = re.search(r"(\d{1,2})(?:er)?\s+([a-zéû]+\.?)\s*(20\d\d)?", re.sub(r"\d+(?:er)?\s*-\s*", "", label))
    if not m or m.group(2) not in MONTHS:
        return None
    return dt.date(int(m.group(3) or EDITION[:4]), MONTHS.index(m.group(2)) + 1, int(m.group(1)))


def patch_agenda(h: str, today: dt.date) -> str:
    m = re.search(r'(<div class="ag">)(.*?)(</div>)', h, re.S)
    if not m:
        return h
    keep = []
    for a in re.findall(r"<a .*?</a>", m.group(2), re.S):
        end = _agenda_end(re.search(r'class="d">(.*?)</span>', a).group(1))
        if end is None or end >= today:
            keep.append(a)
    body = "".join(keep) or '<p class="small">Pas de rendez-vous à venir pour le moment.</p>'
    return h[:m.start()] + m.group(1) + body + m.group(3) + h[m.end():]


# ---------- assemblage ----------
def apply(P: dict, items: list, rubrics: dict, fr_date, updated: str, now: dt.datetime, rates: dict, fx: dict, today: dt.date) -> None:
    ind = indicators(rates, fx)
    u = P["une"]["h"]
    j = u.find("</section>", u.find('class="intro"')) + len("</section>")
    u = u[:j] + section_une(items, rubrics, fr_date, updated, now) + u[j:]
    for a, b in (('<a class="cue" href="#grand-sujet">Le grand sujet</a>', '<a class="cue" href="#a-la-une">À la une</a>'),
                 ('>Le grand sujet</p>', '>Dossier</p>'),
                 ('<h2 id="ess">L\'essentiel</h2>', '<h2 id="ess">Nos dossiers</h2>'),
                 ("Faits arrêtés le 15 décembre 2026 à 10 h 30, cours de clôture du 14 décembre.", "Écrits par une IA à partir des sources citées, avec les faits connus le 15 décembre 2026."),
                 ('<p class="lab" style="margin-top:22px">Les plus récents</p>', '<p class="lab" style="margin-top:22px">À lire aussi</p>'),
                 ("</b>sujets sur le globe", "</b>dossiers sur le globe"),
                 ("<h2>En bref</h2>", "<h2>En bref, mi-décembre</h2>")):
        if a not in u and "grand sujet</p>" not in a:
            print(f"  ! libellé introuvable dans la une : {a[:50]}", file=sys.stderr)
        u = u.replace(a, b, 1)
    # bandeaux par rubrique : le dernier titre passe devant les dossiers
    T = Titles(items, now)
    for rid, (_, color) in rubrics.items():
        sel = T.pick(rid, 1, [])
        if sel:
            it = sel[0]
            new = (f'{_ext(it, "lk")}<p class="kick"><span class="fmt actu">Dernier titre</span><span class="dot">{esc(it["s"])} · {fr_date(_when(it), hour=True)}</span></p>'
                   f'<h3 style="margin-top:8px">{esc(it["t"])}</h3></a>')
            u = re.sub(rf'(<section class="band"(?:(?!</section>).)*?<a class="nm" href="#{rid}">(?:(?!</section>).)*?</div><div class="rv">)',
                       lambda m: m.group(1) + new, u, count=1, flags=re.S)
        p = P[rid]["h"]
        k = p.find("</section>") + len("</section>")
        P[rid]["h"] = p[:k] + section_rubrique(items, rid, rubrics, fr_date, now) + p[k:]
        P[rid]["h"] = refresh_tiles(P[rid]["h"], ind)
    P["geopolitique"]["h"] = P["geopolitique"]["h"].replace("Relations et tensions de la semaine", "Relations et tensions suivies (15 déc. 2026)")
    P["une"]["h"] = patch_agenda(patch_tiles(u, ind), today)
    P["indicateurs"]["h"] = patch_table(P["indicateurs"]["h"], ind)
