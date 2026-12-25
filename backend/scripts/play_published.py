"""People who play on a local copy of the published version, for scripts/rehearse-release.sh.

    play_published.py <url> play <code>   three accounts, whole games, games half-way and one with
                                          everything pending (auctions, an offer, a counter-offer)
    play_published.py <url> look <file>   what they see through the API, saved to compare it later
    play_published.py <url> new           games that only the new version knows how to create

The names of the games it made are kept in games.json, next to the saved files (WORK).
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import time
from pathlib import Path

import httpx
from PIL import Image

URL, MODE = sys.argv[1], sys.argv[2]
WORK = Path(os.environ["WORK"])
PASSWORD = "una-contraseña-larga"  # noqa: S105 - accounts of a database thrown away at the end
EXTRAS = {"streetlights": True, "streetlights_anytime": True, "divine_pardon": True}


def call(c: httpx.Client, method: str, path: str, **body):
    r = c.request(method, path, json=body)
    if not r.is_success:
        sys.exit(f"{method} {path}: {r.status_code} {r.text[:300]}")
    return r.json() if r.content else None


def person(name: str, code: str | None = None) -> httpx.Client:
    # the origin is the public address of both versions; only the port each listens on changes
    c = httpx.Client(base_url=f"{URL}/api", trust_env=False, timeout=30, headers={
        "X-Requested-With": "ptaspoly", "Origin": os.environ["PTASPOLY_PUBLIC_URL"]})
    email = f"{name.lower()}@example.com"
    if code:
        call(c, "POST", "/auth/register", code=code, email=email, password=PASSWORD, display_name=name,
             locale="es", address="n", accept_legal=True, adult=True)
    else:
        call(c, "POST", "/auth/login", email=email, password=PASSWORD)
    return c


ana, bea, carmen = (person(n, sys.argv[3] if MODE == "play" else None) for n in ("Ana", "Bea", "Carmen"))
games: dict[str, str] = json.loads((WORK / "games.json").read_text()) if MODE != "play" else {}


def game(name: str, board: str, rules: dict | None = None, bots: int = 2, auto: bool = True,
         people: tuple = (bea,), start: bool = True, **settings) -> str:
    g = call(ana, "POST", "/games", name=name, board_id=board, bots=bots,
             settings={"rules": rules or {}, **settings})["id"]
    for p in people:
        call(p, "POST", f"/games/{g}/join")
    if start:
        call(ana, "POST", f"/games/{g}/start")
        for p in (ana, *people) if auto else ():
            call(p, "POST", f"/games/{g}/autopilot", on=True)
    games[name] = g
    return g


def play_by_hand(g: str, until_turn: int) -> None:
    order = ("buy", "end_turn", "roll", "pay_fine", "pick_streetlight", "pay_debt")
    end = time.time() + 60
    while time.time() < end:
        for c in (ana, bea):
            s = call(c, "GET", f"/games/{g}")
            can = s["allowed_actions"]
            last = s["turn_number"] >= until_turn and s["my_turn"] and "decline" in can
            move = "decline" if last else next((a for a in order if a in can), None)
            if s["my_turn"] and move:
                extra = {"choice": 1} if move == "pick_streetlight" else {}
                c.post(f"/games/{g}/actions", json={"type": move, "version": s["version"], **extra})
            if last:
                return
    sys.exit("the game by hand did not reach its turn")


def offers(g: str) -> None:
    s, other = call(ana, "GET", f"/games/{g}"), call(bea, "GET", f"/games/{g}")["me"]
    me = s["me"]

    def streets(pid: int) -> list[str]:
        return [k for k, p in s["state"]["properties"].items() if p.get("owner") == f"p{pid}" and not p.get("level")]

    mine, theirs = streets(me), streets(other)
    one = call(ana, "POST", f"/games/{g}/trades", to=other, note="¿Hace?",
               give={"cash": 20, "squares": mine[:1]}, receive={"cash": 1, "squares": theirs[:1]})
    call(bea, "POST", f"/trades/{one['id']}/reject")
    two = call(ana, "POST", f"/games/{g}/trades", to=other,
               give={"cash": 50, "squares": mine[1:2]}, receive={"cash": 1, "squares": theirs[1:2]})
    call(bea, "POST", f"/games/{g}/trades", to=me, counter_of=two["id"],
         give={"cash": 5, "squares": theirs[1:2]}, receive={"cash": 60, "squares": mine[1:2]})


if MODE == "play":
    for i, board in enumerate(("default", "usc", "default")):
        game(f"Entera {i}", board, {"max_rounds": 12, **(EXTRAS if i else {})})
    for i, board in enumerate(("usc", "default")):
        game(f"A medias {i}", board, EXTRAS if i else {}, bots=3, people=(bea, carmen))
    game("Sala", "usc", bots=1, start=False)
    busy = game("Con todo", "default", EXTRAS, bots=1, auto=False)
    picture = io.BytesIO()
    Image.new("RGB", (640, 480), "#366c29").save(picture, "JPEG")
    call(ana, "POST", f"/games/{busy}/messages", text="¿Quen quere Cíes? ñ")
    call(bea, "POST", f"/games/{busy}/messages", text="Mira", image=base64.b64encode(picture.getvalue()).decode())
    play_by_hand(busy, 36)
    offers(busy)
elif MODE == "new":
    from ptaspoly_engine.config_loader import list_boards, list_jails

    config = os.environ["PTASPOLY_CONFIG_DIR"]
    for board in list_boards(config):
        game(f"Nueva {board}", board, EXTRAS, bots=1)
    for jail in list_jails(config, "default"):
        game(f"Nueva {jail}", "default", EXTRAS, bots=1, jail=jail)
elif MODE == "look":
    seen = {}
    for name, g in games.items():
        seen[name] = {part or "/game": call(ana, "GET", f"/games/{g}{part}") for part in ("", "/messages", "/trades", "/events")}
        seen[name]["/game"]["allowed_actions"].sort()
    (WORK / sys.argv[3]).write_text(json.dumps(seen, sort_keys=True))
(WORK / "games.json").write_text(json.dumps(games))
