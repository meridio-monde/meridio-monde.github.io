"""Visuels Meridio générés (aucune photo de média) : images de post 4:5, aperçus de lien, avatar et bannière Bluesky.

Fonds : vues de la Terre reconstituées d'après l'imagerie de la NASA (domaine public), choisies selon le pays cité.
Polices dans scripts/fonts : Space Grotesk et Inter (licence OFL), DejaVu en secours. Voir les fichiers LICENSE.
"""
from __future__ import annotations

import io
import math
import random
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

FONTS = Path(__file__).resolve().parent / "fonts"
BG, BG2 = (4, 9, 20), (10, 22, 48)
CYAN, BLUE, INK, SOFT, MUTE = (79, 216, 235), (61, 107, 255), (237, 242, 248), (195, 206, 221), (142, 156, 180)
RUBRIC_COLORS = {
    "geopolitique": (255, 122, 92), "macroeconomie": (79, 216, 235), "marches": (242, 193, 78), "entreprises": (180, 156, 255),
    "technologie": (91, 140, 255), "energie-climat": (111, 211, 154), "societe": (255, 143, 182), "sciences": (143, 227, 255),
}
MAX_BYTES = 900_000  # Bluesky refuse les images de plus de 1 000 000 octets


def background(w: int, h: int, accent=CYAN, seed: int = 0) -> Image.Image:
    """Fond dégradé nuit + halos + grille de méridiens, déterministe pour un même jour."""
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    for y in range(h):  # dégradé vertical
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(BG[i] * (1 - t) + BG2[i] * t) for i in range(3)))
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    rnd = random.Random(seed)
    for col, (cx, cy, r) in ((accent, (w * 0.85, h * 0.12, w * 0.55)), (BLUE, (w * 0.05, h * 0.75, w * 0.6))):
        cx += rnd.uniform(-0.05, 0.05) * w
        g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(int(c * 0.35) for c in col))
    glow = glow.filter(ImageFilter.GaussianBlur(w / 7))
    img = ImageChops.add(img, glow)
    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    o = ImageDraw.Draw(over)
    cx, cy, R = w * 0.78, h * 0.30, min(w, h) * 0.42  # globe filaire en arrière-plan
    for k in range(-3, 4):
        rx = abs(R * math.cos(k * math.pi / 8))
        o.ellipse([cx - rx, cy - R, cx + rx, cy + R], outline=(*CYAN, 26), width=2)
    for k in range(-3, 4):
        yy = cy + R * math.sin(k * math.pi / 8)
        rx = R * math.cos(k * math.pi / 8)
        o.line([(cx - rx, yy), (cx + rx, yy)], fill=(*CYAN, 22), width=2)
    o.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(*CYAN, 40), width=3)
    img = Image.alpha_composite(img.convert("RGBA"), over)
    return img


def logo(d: ImageDraw.ImageDraw, x: int, y: int, s: int) -> None:
    """Logo Meridio : cercle, méridien et équateur (reprend favicon.svg)."""
    r = s / 2
    cx, cy = x + r, y + r
    w = max(2, int(s * 0.07))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CYAN, width=w)
    d.ellipse([cx - r * 0.45, cy - r + w, cx + r * 0.45, cy + r - w], outline=INK, width=w)
    d.line([(cx - r + w, cy), (cx + r - w, cy)], fill=INK, width=w)


def wrap(text: str, f: ImageFont.FreeTypeFont, width: int, d: ImageDraw.ImageDraw) -> list[str]:
    words, lines, cur = [x for x in re.split(r"[ \t\n]+", text) if x], [], ""
    for wd in words:
        test = (cur + " " + wd).strip()
        if d.textlength(test, font=f) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def fit_text(text: str, d, width: int, max_lines: int, sizes=(86, 78, 70, 64, 58, 52, 46)) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    for s in sizes:
        f = font(s, True, True)
        lines = wrap(text, f, width, d)
        if len(lines) <= max_lines:
            return f, lines
    f = font(sizes[-1], True, True)
    lines = wrap(text, f, width, d)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" ,;:") + "…"
    return f, lines


def to_jpeg(img: Image.Image) -> bytes:
    rgb = img.convert("RGB")
    for q in (90, 85, 80, 72, 64, 55):
        buf = io.BytesIO()
        rgb.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
        if buf.tell() <= MAX_BYTES:
            return buf.getvalue()
    raise RuntimeError("image trop lourde")


# ---------- images des posts ----------
IMG = Path(__file__).resolve().parent.parent / "site" / "img"
W, H, M = 1080, 1350, 76
CREDIT = "Vue de la Terre : NASA"
# pays et villes (sans accents) -> vue régionale. Les images situent le sujet, elles ne montrent jamais l'événement.
REGIONS = {
    "russie": "russie russe russes moscou poutine kremlin kazakhstan siberie",
    "moyen-orient": "israel israelien israelienne iran iranien iranienne gaza liban libanais beyrouth hezbollah syrie syrien damas irak yemen houthis arabie saoudite emirats qatar "
                    "jordanie palestinien palestiniens palestine cisjordanie jerusalem teheran ormuz golfe turquie turc ankara erdogan egypte egyptien caire finul",
    "afrique": "afrique africain africaine africains senegal senegalais mali burkina niger nigeria congo rdc rwanda soudan ethiopie kenya tchad cameroun gabon "
               "algerie algerien maroc marocain tunisie tunisien libye guinee ghana benin togo togolais madagascar angola mozambique ouganda somalie sahel dakar",
    "asie-est": "chine chinois chinoise pekin taiwan japon japonais tokyo coree seoul pyongyang hongkong mongolie",
    "asie-sud": "inde indien indienne delhi pakistan bangladesh nepal afghanistan taliban sri birmanie thailande vietnam cambodge malaisie indonesie philippines singapour",
    "amerique-latine": "bresil bresilien lula argentine milei chili perou colombie venezuela caracas bolivie equateur mexique mexicain cuba cubain haiti panama paraguay uruguay guatemala",
    "amerique-nord": "etats-unis etatsunien americain americaine americains trump washington canada canadien ottawa fed californie texas floride york nvidia tesla openai anthropic google apple microsoft wall",
    "oceanie": "australie australien sydney fidji fiji zelande caledonie papouasie vanuatu samoa",
    "arctique": "arctique groenland islande norvege suede finlande danemark svalbard banquise",
    "europe": "france francais francaise paris macron lecornu allemagne allemand berlin italie italien italiens rome meloni espagne espagnol madrid portugal belgique bruxelles suisse "
              "autriche pologne varsovie hongrie roumanie bulgarie grece grecque serbie croatie ukraine ukrainien ukrainienne kiev zelensky europe europeen europeenne ue bce "
              "royaume-uni britannique londres irlande pays-bas stellantis citroen renault rennes livret",
}
DEFAULT_VIEW = {"energie-climat": "illus/region-ocean.jpg", "sciences": "globe-poster.jpg", "technologie": "globe-poster.jpg"}


def font(size: int, bold: bool = False, title: bool = False) -> ImageFont.FreeTypeFont:
    """Mêmes polices que le site : Space Grotesk pour les titres, Inter pour le reste ; DejaVu en secours."""
    try:
        f = ImageFont.truetype(str(FONTS / ("SpaceGrotesk.ttf" if title else "Inter.ttf")), size)
        f.set_variation_by_axes([700 if bold else 500] if title else [min(32, max(14, size)), 650 if bold else 430])
        return f
    except OSError:
        return ImageFont.truetype(str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def clean(t: str) -> str:
    """Espaces fines remplacées (absentes des polices) et ponctuation jamais seule en début de ligne."""
    t = t.replace("\u202f", "\u00a0").replace("\u2011", "-")
    return re.sub(r"« ", "«\u00a0", re.sub(r" ([?!:;»%€$])", "\u00a0\\1", t))


def region_of(title: str) -> str:
    """Première région citée dans le titre ("" si aucune)."""
    words = re.findall(r"[a-z]+(?:-[a-z]+)?", unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower())
    words = [x for w in words for x in ((w, *w.split("-")) if "-" in w else (w,))]
    for w in words:
        for reg, keys in REGIONS.items():
            if w in _KEYS[reg]:
                return reg
    return ""


_KEYS = {r: set(k.split()) for r, k in REGIONS.items()}


def view(title: str, rubric: str) -> Path:
    reg = region_of(title)
    p = IMG / (f"illus/region-{reg}.jpg" if reg else DEFAULT_VIEW.get(rubric, "illus/region-monde.jpg"))
    return p if p.exists() else IMG / "globe-poster.jpg"


def scene(path: Path, w: int, h: int, accent, dark: float = 0.0, side: bool = False) -> Image.Image:
    """Photo satellite plein cadre, assombrie là où se pose le texte."""
    im = Image.open(path).convert("RGB")
    k = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * k), math.ceil(im.height * k)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h))
    im = im.filter(ImageFilter.UnsharpMask(3, 60, 2))
    lum = ImageStat.Stat(im.crop((0, 0, w, h if side else int(h * 0.45))).convert("L")).mean[0]
    im = ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(min(1.9, max(1.05, 88 / max(lum, 1))))).enhance(1.12)
    mask = Image.new("L", (1, h) if not side else (w, 1))
    n = w if side else h
    for i in range(n):
        t = i / n
        v = (0.94 - 0.9 * max(0.0, t - 0.38) / 0.62) if side else (0.42 * max(0.0, 1 - t / 0.16) + 0.95 * min(1.0, max(0.0, (t - 0.24) / 0.30)))
        mask.putpixel((i, 0) if side else (0, i), int(255 * min(0.95, max(v, dark))))
    im = Image.composite(Image.new("RGB", (w, h), BG), im, mask.resize((w, h)))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 10], fill=accent)
    return im.convert("RGBA")


def brand(d, x: int, y: int, right: str = "", w: int = W) -> None:
    logo(d, x, y, 52)
    d.text((x + 68, y + 4), "Meridio", font=font(38, True, True), fill=INK)
    if right:
        f = font(27, True)
        d.text((w - x - d.textlength(right, font=f), y + 11), right, font=f, fill=INK)


def pill(d, x: int, y: int, label: str, accent) -> None:
    f = font(27, True)
    tw = d.textlength(label, font=f)
    d.rounded_rectangle([x, y, x + tw + 40, y + 52], radius=26, fill=accent)
    d.text((x + 20, y + 26), label, font=f, fill=BG, anchor="lm")


def foot(d, left: str, right: str = "meridio-monde.github.io") -> None:
    d.text((M, H - 92), left, font=font(26), fill=MUTE)
    f = font(28, True)
    d.text((W - M - d.textlength(right, font=f), H - 94), right, font=f, fill=CYAN)


def lines_up(d, lines: list, f, bottom: int, x: int = M, fill=INK, lh: float = 1.14) -> int:
    """Écrit des lignes posées sur `bottom` et rend la position du haut."""
    y = bottom - int(len(lines) * f.size * lh)
    for i, ln in enumerate(lines):
        d.text((x, y + int(i * f.size * lh)), ln, font=f, fill=fill)
    return y


def fit(text: str, d, width: int, max_lines: int, sizes) -> tuple:
    text = clean(text)
    for s in sizes:
        f = font(s, True, True)
        ls = wrap(text, f, width, d)
        if len(ls) <= max_lines:
            return f, ls
    return fit_text(text, d, width, max_lines, sizes[-1:])


def slide(*, title: str, source: str, rubric_id: str, rubric_label: str, date_fr: str, index: str = "", kicker: str = "") -> bytes:
    """Un titre d'actualité sur la vue satellite de la région concernée."""
    accent = RUBRIC_COLORS.get(rubric_id, CYAN)
    img = scene(view(title, rubric_id), W, H, accent)
    d = ImageDraw.Draw(img)
    brand(d, M, 60, index or date_fr)
    d.line([(M, H - 122), (W - M, H - 122)], fill=(60, 76, 104), width=2)
    foot(d, CREDIT)
    d.text((M, H - 190), f"Source : {source}", font=font(32, True), fill=SOFT)
    f, ls = fit(title, d, W - 2 * M, 7, (84, 76, 70, 64, 58, 52))
    y = lines_up(d, ls, f, H - 225)
    pill(d, M, y - 78, rubric_label, accent)
    if kicker:
        d.text((M, y - 128), kicker, font=font(32, True), fill=INK)
    return to_jpeg(img)


def cover(*, headline: str, titles: list, date_fr: str) -> bytes:
    """Couverture du carrousel : les sujets du jour, numérotés."""
    img = scene(view(titles[0][0], titles[0][1]), W, H, CYAN)
    d = ImageDraw.Draw(img)
    brand(d, M, 60, date_fr)
    foot(d, CREDIT, "La suite en images →")
    d.line([(M, H - 122), (W - M, H - 122)], fill=(60, 76, 104), width=2)
    ft = font(37, True)
    blocks = [(wrap(clean(t), ft, W - 2 * M - 74, d)[:3], RUBRIC_COLORS.get(r, CYAN)) for t, r in titles]
    y = H - 160 - sum(len(b) * 47 + 30 for b, _ in blocks)
    top = y
    for i, (b, col) in enumerate(blocks):
        d.text((M, y - 6), str(i + 1), font=font(52, True, True), fill=col)
        for ln in b:
            d.text((M + 74, y), ln, font=ft, fill=INK)
            y += 47
        y += 30
    f, ls = fit(headline, d, W - 2 * M, 3, (104, 94, 84))
    lines_up(d, ls, f, top - 34)
    return to_jpeg(img)


def chart(*, name: str, value: str, change: str, up: bool, points: list, source: str, date_fr: str, fmt, day) -> bytes:
    """Courbe d'un repère (pétrole, taux, change) sur trois mois."""
    accent = RUBRIC_COLORS["marches"]
    img = background(W, H, accent, seed=5)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=accent)
    brand(d, M, 60, date_fr)
    pill(d, M, 176, "Le chiffre du jour", accent)
    f, ls = fit(name, d, W - 2 * M, 2, (60, 54, 48))
    y = 262
    for ln in ls:
        d.text((M, y), ln, font=f, fill=INK)
        y += int(f.size * 1.16)
    size = 170
    while d.textlength(clean(value), font=font(size, True, True)) > W - 2 * M:
        size -= 8
    d.text((M, y + 6), clean(value), font=font(size, True, True), fill=accent)
    y += int(size * 1.2) + 10
    for ln in wrap(clean(change), font(36, True), W - 2 * M, d)[:2]:
        d.text((M, y), ln, font=font(36, True), fill=SOFT)
        y += 48
    # courbe
    x0, x1, y0, y1 = M, W - M - 6, y + 70, H - 220
    vs = [v for _, v in points]
    lo, hi = min(vs), max(vs)
    pad = (hi - lo or 1) * 0.12
    X = lambda i: x0 + (x1 - x0) * i / (len(vs) - 1)
    Y = lambda v: y1 - (y1 - y0) * (v - lo + pad) / (hi - lo + 2 * pad)
    fs = font(26)
    for v, dy in ((hi, -36), (lo, 10)):
        d.line([(x0, Y(v)), (x1, Y(v))], fill=(52, 68, 98), width=2)
        d.text((x0, Y(v) + dy), clean(fmt(v)), font=fs, fill=SOFT)
    pts = [(X(i), Y(v)) for i, v in enumerate(vs)]
    area = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(area).polygon(pts + [(x1, y1), (x0, y1)], fill=(*accent, 38))
    img = Image.alpha_composite(img, area)
    d = ImageDraw.Draw(img)
    d.line(pts, fill=accent, width=7, joint="curve")
    ex, ey = pts[-1]
    d.ellipse([ex - 13, ey - 13, ex + 13, ey + 13], fill=accent, outline=INK, width=4)
    d.text((x0, y1 + 16), day(points[0][0]), font=fs, fill=MUTE)
    lab = day(points[-1][0])
    d.text((x1 - d.textlength(lab, font=fs), y1 + 16), lab, font=fs, fill=MUTE)
    d.line([(M, H - 122), (W - M, H - 122)], fill=(60, 76, 104), width=2)
    foot(d, f"Source : {source}")
    return to_jpeg(img)


def quiz(*, question: str, options: list, date_fr: str) -> bytes:
    accent = (180, 156, 255)
    img = background(W, H, accent, seed=9)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=accent)
    brand(d, M, 60, date_fr)
    pill(d, M, 190, "Quiz éco", accent)
    f, ls = fit(question, d, W - 2 * M, 5, (76, 68, 62, 56, 50))
    y = 276
    for ln in ls:
        d.text((M, y), ln, font=f, fill=INK)
        y += int(f.size * 1.16)
    fo = font(36, True)
    rows = [wrap(clean(o), fo, W - 2 * M - 130, d)[:2] for o in options]
    hs = [92 + (len(r) - 1) * 44 for r in rows]
    y = max(y + 40, H - 160 - sum(hs) - 18 * (len(rows) - 1))
    for k, (r, h) in enumerate(zip(rows, hs)):
        d.rounded_rectangle([M, y, W - M, y + h], radius=24, fill=(16, 28, 58), outline=(74, 92, 140), width=3)
        d.ellipse([M + 22, y + h / 2 - 28, M + 78, y + h / 2 + 28], fill=accent)
        d.text((M + 50, y + h / 2), "ABCD"[k], font=font(32, True), fill=BG, anchor="mm")
        for i, ln in enumerate(r):
            d.text((M + 102, y + h / 2 + (i - (len(r) - 1) / 2) * 44), ln, font=fo, fill=INK, anchor="lm")
        y += h + 18
    d.line([(M, H - 122), (W - M, H - 122)], fill=(60, 76, 104), width=2)
    foot(d, "La réponse est sur le site")
    return to_jpeg(img)


def message(*, headline: str, kicker: str, date_fr: str, sub: str = "") -> bytes:
    """Présentation et soutien : le globe et une phrase."""
    img = scene(IMG / "globe-poster.jpg", W, H, CYAN)
    d = ImageDraw.Draw(img)
    brand(d, M, 60, date_fr)
    d.line([(M, H - 122), (W - M, H - 122)], fill=(60, 76, 104), width=2)
    foot(d, CREDIT)
    f, ls = fit(headline, d, W - 2 * M, 6, (96, 86, 76, 68))
    y = lines_up(d, ls, f, H - 180)
    pill(d, M, y - 78, kicker, CYAN)
    return to_jpeg(img)


def card(*, headline: str, kicker: str, rubric_id: str = "", path: Path | None = None, photo_title: str = "") -> bytes:
    """Aperçu de lien 1200×630 : réseaux sociaux, messageries et carte cliquable Bluesky."""
    w, h, m = 1200, 630, M
    accent = RUBRIC_COLORS.get(rubric_id, CYAN)
    img = scene(path or view(photo_title or headline, rubric_id), w, h, accent, side=True)
    d = ImageDraw.Draw(img)
    brand(d, m, 54, w=w)
    f, ls = fit(headline, d, 800, 4, (78, 70, 62, 56, 50, 44))
    y = lines_up(d, ls, f, h - 118)
    pill(d, m, y - 74, kicker, accent)
    d.text((m, h - 74), "meridio-monde.github.io", font=font(27, True), fill=CYAN)
    fc = font(18)
    d.text((w - 28 - d.textlength(CREDIT, font=fc), h - 34), CREDIT, font=fc, fill=SOFT)
    return to_jpeg(img)


def avatar() -> bytes:
    S = 1000
    img = background(S, S, CYAN, seed=7)
    d = ImageDraw.Draw(img)
    logo(d, 230, 230, 540)
    return to_jpeg(img)


def banner() -> bytes:
    W, H = 3000, 1000
    img = background(W, H, CYAN, seed=11)
    d = ImageDraw.Draw(img)
    logo(d, 820, 330, 300)
    d.text((1180, 330), "MERIDIO", font=font(170, True), fill=INK)
    d.text((1190, 540), "L'actualité du monde, en clair, chaque matin", font=font(64), fill=SOFT)
    return to_jpeg(img)
