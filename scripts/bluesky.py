"""Publie chaque matin sur Bluesky les titres forts du fil Meridio.

Bibliothèque standard uniquement. Ne fait rien (sans erreur) tant que le compte
n'est pas configuré : config.json « bluesky_handle » + secret GitHub
BLUESKY_APP_PASSWORD (mot de passe d'application, jamais le vrai mot de passe).
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
PDS = "https://bsky.social/xrpc/"
PRIORITY = ["geopolitique", "macroeconomie", "marches", "energie-climat", "technologie", "entreprises", "sciences", "societe"]
ENGLISH_SOURCES = {"BCE", "Réserve fédérale"}  # communiqués en anglais
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def call(method: str, body: dict, token: str = "") -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(PDS + method, data=json.dumps(body).encode(), headers=headers)
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} sur {method} : {e.read().decode('utf-8', 'replace')[:300]}") from None


def pick(items: list, n: int = 3) -> list:
    """Un titre par rubrique, dans l'ordre de priorité, les plus récents d'abord."""
    items = sorted((it for it in items if it.get("s") not in ENGLISH_SOURCES),
                   key=lambda it: it.get("d") or "", reverse=True)
    chosen, seen = [], set()
    for rub in PRIORITY:
        for it in items:
            if it.get("r") == rub and it["t"] not in seen:
                chosen.append(it)
                seen.add(it["t"])
                break
        if len(chosen) == n:
            break
    return chosen


def compose(items: list, today: dt.date) -> str:
    head = f"🌍 L'essentiel du monde ce matin, {today.day} {MONTHS[today.month - 1]}\n\n"
    tail = "\n\nLe fil complet, mis à jour chaque matin 👇"
    budget = 290 - len(head) - len(tail)
    cap = budget // max(len(items), 1) - 3  # place égale pour chaque titre
    lines = []
    for it in items:
        t = it["t"].strip()
        if len(t) > cap:
            t = t[: cap - 1].rstrip(" ,:;-") + "…"
        lines.append("• " + t)
    return head + "\n".join(lines) + tail


def main() -> int:
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    handle = (cfg.get("bluesky_handle") or "").strip().lstrip("@")
    password = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()
    if not (handle and password):
        print("Bluesky : non configuré, rien à publier.")
        return 0
    site = (cfg.get("site_url") or "https://meridio-monde.github.io/").rstrip("/") + "/"
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).date()

    state_file = ROOT / "data" / "bluesky-last.txt"
    if state_file.exists() and state_file.read_text().strip() == today.isoformat():
        print("Bluesky : déjà publié aujourd'hui.")
        return 0

    fil = json.loads((ROOT / "data" / "fil.json").read_text(encoding="utf-8"))
    chosen = pick(fil.get("items", []))
    if not chosen:
        print("Bluesky : fil vide, rien à publier.")
        return 0
    text = compose(chosen, today)

    session = call("com.atproto.server.createSession", {"identifier": handle, "password": password})
    record = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "langs": ["fr"],
        "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "embed": {
            "$type": "app.bsky.embed.external",
            "external": {
                "uri": site + "fil.html",
                "title": "Le fil Meridio : l'actualité du monde",
                "description": "Géopolitique, économie, marchés, climat, technologie : les titres essentiels du jour, en français, mis à jour chaque matin.",
            },
        },
    }
    res = call("com.atproto.repo.createRecord",
               {"repo": session["did"], "collection": "app.bsky.feed.post", "record": record}, session["accessJwt"])
    state_file.write_text(today.isoformat() + "\n")
    print("Bluesky : publié", res.get("uri", ""))
    print(text)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # une panne de Bluesky ne doit jamais bloquer le site
        print(f"! Bluesky : {e}"[:400], file=sys.stderr)
        sys.exit(0)
