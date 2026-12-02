"""Upgrade a database that holds games from the first release, then run check-games.

Used by CI against MariaDB (needs an empty database in PTASPOLY_DATABASE_URL):

    python tests/compat/migrate_with_games.py

It creates the oldest schema, stores the MVP saved games in it the way that release did,
runs every migration up to head and fails if any of those games no longer loads or plays.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, create_engine, insert

from ptaspoly_api.cli import check_games
from ptaspoly_api.settings import get_settings

FIRST_REVISION = "cef39a3ce044"
SAVED = Path(__file__).parent / "saved"


def upgrade(revision: str) -> None:
    command.upgrade(Config(str(Path(__file__).parents[2] / "alembic.ini")), revision)


def dump(value) -> str:
    # reflected MariaDB JSON columns are plain LONGTEXT
    return json.dumps(value, ensure_ascii=False)


def seed(url: str) -> int:
    engine = create_engine(url)
    meta = MetaData()
    meta.reflect(engine)
    users, games, parts = meta.tables["users"], meta.tables["games"], meta.tables["game_participants"]
    now = datetime(2026, 11, 20, 12, 0)
    count = 0
    with engine.begin() as db:
        uid = {}
        for i in range(6):
            uid[f"p{i}"] = db.execute(insert(users).values(
                email=f"p{i}@example.com", password_hash="x", display_name=f"P{i}", piece="octopus",
                avatar_color="#366c29", locale="es", is_admin=False, created_at=now,
            )).inserted_primary_key[0]
        for n, path in enumerate(sorted(SAVED.glob("mvp-*seed*.json"))):
            doc = json.loads(path.read_text())
            board = json.loads((SAVED / doc["board"]).read_text())
            state = doc["state"]
            gid = db.execute(insert(games).values(
                public_id=f"compat{n:04d}", name=path.stem[:60], created_by=uid["p0"], status="active",
                board_id="default", board_snapshot=dump(board), settings=dump({"rules": state["rules"]}), state=dump(state),
                version=1, turn_number=state["turn_number"], created_at=now, started_at=now,
            )).inserted_primary_key[0]
            seats = {}
            for seat, player in enumerate(state["players"]):
                seats[player["id"]] = db.execute(insert(parts).values(
                    game_id=gid, user_id=uid[player["id"]], seat=seat, piece=f"piece{seat}",
                    status="bankrupt" if player["bankrupt"] else "active", consecutive_timeouts=0, joined_at=now,
                )).inserted_primary_key[0]
            # the API names engine players after their participant row ("p<id>")
            text = json.dumps(state)
            for old in seats:
                text = text.replace(f'"{old}"', f'"@{old}"')
            for old, pid in seats.items():
                text = text.replace(f'"@{old}"', f'"p{pid}"')
            current = seats[state["players"][state["current"]]["id"]]
            db.execute(games.update().where(games.c.id == gid).values(
                state=text, current_participant_id=current))
            count += 1
    return count


def main() -> int:
    url = get_settings().database_url
    upgrade(FIRST_REVISION)
    print(f"stored {seed(url)} games with the first schema")
    upgrade("head")
    return check_games()


if __name__ == "__main__":
    sys.exit(main())
