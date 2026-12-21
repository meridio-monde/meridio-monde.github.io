"""Visuels Meridio générés (aucune photo de média) : image de post 4:5, avatar et bannière Bluesky.

Pillow + polices DejaVu fournies dans scripts/fonts (licence Bitstream Vera, voir LICENSE-DejaVu.txt).
"""
from __future__ import annotations

import io
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONTS = Path(__file__).resolve().parent / "fonts"
BG, BG2 = (4, 9, 20), (10, 22, 48)
CYAN, BLUE, INK, SOFT, MUTE = (79, 216, 235), (61, 107, 255), (237, 242, 248), (195, 206, 221), (142, 156, 180)
RUBRIC_COLORS = {
    "geopolitique": (255, 122, 92), "macroeconomie": (79, 216, 235), "marches": (242, 193, 78), "entreprises": (180, 156, 255),
    "technologie": (91, 140, 255), "energie-climat": (111, 211, 154), "societe": (255, 143, 182), "sciences": (143, 227, 255),
}
MAX_BYTES = 900_000  # Bluesky refuse les images de plus de 1 000 000 octets


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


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
    words, lines, cur = text.split(), [], ""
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
        f = font(s, True)
        lines = wrap(text, f, width, d)
        if len(lines) <= max_lines:
            return f, lines
    f = font(sizes[-1], True)
    lines = wrap(text, f, width, d)[:max_lines]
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


def post_image(*, kicker: str, headline: str, rubric_id: str, rubric_label: str, date_fr: str,
               big: str = "", sub: str = "", footer: str = "meridio-monde.github.io") -> bytes:
    """Image portrait 1080×1350 (4:5)."""
    W, H, M = 1080, 1350, 84
    accent = RUBRIC_COLORS.get(rubric_id, CYAN)
    img = background(W, H, accent, seed=sum(map(ord, date_fr)))
    d = ImageDraw.Draw(img)
    logo(d, M, M, 64)
    d.text((M + 84, M + 6), "MERIDIO", font=font(46, True), fill=INK)
    d.text((M + 84, M + 58), "Le monde, en clair", font=font(24), fill=MUTE)
    # pastille rubrique
    fr = font(30, True)
    lab = rubric_label.upper()
    tw = d.textlength(lab, font=fr)
    y0 = 300
    d.rounded_rectangle([M, y0, M + tw + 44, y0 + 58], radius=29, fill=accent)
    d.text((M + 22, y0 + 12), lab, font=fr, fill=BG)
    y = y0 + 110
    if kicker:
        d.text((M, y), kicker, font=font(34, True), fill=accent)
        y += 62
    if big:
        fb = font(150, True)
        while d.textlength(big, font=fb) > W - 2 * M and fb.size > 70:
            fb = font(fb.size - 10, True)
        d.text((M, y), big, font=fb, fill=INK)
        y += int(fb.size * 1.25)
    f, lines = fit_text(headline, d, W - 2 * M, 5 if big else 7, sizes=(70, 64, 58, 52, 46) if big else (86, 78, 70, 64, 58, 52, 46))
    for ln in lines:
        d.text((M, y), ln, font=f, fill=INK)
        y += int(f.size * 1.22)
    if sub:  # contexte : le titre d'actualité, en plus petit
        y += 30
        d.line([(M, y), (M + 120, y)], fill=accent, width=5)
        y += 34
        fs = font(38)
        for ln in wrap(sub, fs, W - 2 * M, d)[:5]:
            d.text((M, y), ln, font=fs, fill=SOFT)
            y += 52
    # pied
    d.line([(M, H - 170), (W - M, H - 170)], fill=(*MUTE, 255), width=2)
    d.text((M, H - 140), date_fr, font=font(34, True), fill=INK)
    d.text((M, H - 92), footer, font=font(30), fill=CYAN)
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
