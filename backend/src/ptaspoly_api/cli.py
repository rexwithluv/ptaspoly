"""Admin commands.

    python -m ptaspoly_api.cli create-invite --admin --uses 1 --days 7
    python -m ptaspoly_api.cli check-worker     # is the worker heartbeat fresh? (by hand; the probe uses bare Python)
    python -m ptaspoly_api.cli check-games      # every saved game loads and plays (run before a release starts)
    python -m ptaspoly_api.cli rehearse         # migrations + check-games on a copy of the real data
    python -m ptaspoly_api.cli reset-2fa EMAIL  # two-step verification off, for a lost phone (#129)
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta

from .db import get_sessionmaker, utcnow
from .models import Invitation
from .security import new_code
from .settings import get_settings


def create_invite(admin: bool, uses: int, days: int) -> None:
    with get_sessionmaker()() as db:
        inv = Invitation(
            code=new_code(),
            max_uses=uses,
            grants_admin=admin,
            expires_at=utcnow() + timedelta(days=days),
        )
        db.add(inv)
        db.commit()
        print(f"Code: {inv.code}")
        print(f"Link: {get_settings().public_url}/invite/{inv.code}")


def check_worker(max_age_seconds: int) -> int:
    from .worker import HEARTBEAT

    try:
        last = datetime.fromisoformat(HEARTBEAT.read_text().strip())
    except (OSError, ValueError):
        return 1
    return 0 if (utcnow() - last).total_seconds() < max_age_seconds else 1


def check_games() -> int:
    from .services.integrity import check_games as run

    with get_sessionmaker()() as db:
        checked, problems = run(db)
    for p in problems:
        print(f"BROKEN game {p.game} ({p.status}): {p.problem}", file=sys.stderr)
    if problems:
        games = len({p.game for p in problems})
        print(f"{games} of {checked} games would break with this release; not starting it.", file=sys.stderr)
        return 1
    print(f"OK: {checked} games load and play with this release.")
    return 0


def rehearse() -> int:
    """Run this release's migrations and check-games on the rehearsal database (issue #32).

    The init container before it loads the newest pre-release copy into that database, so a
    migration or a game that would break is found before the real data is touched.
    Needs DB_HOST and MARIADB_ROOT_PASSWORD; without the password it is skipped (exit 0).
    """
    import os
    from urllib.parse import quote

    password = os.environ.get("MARIADB_ROOT_PASSWORD", "")
    host = os.environ.get("DB_HOST", "")
    database = os.environ.get("REHEARSAL_DB", "ptaspoly_rehearsal")
    if not password or not host:
        print("rehearsal skipped: no MariaDB root password or host")
        return 0
    port = os.environ.get("DB_PORT", "3306")
    os.environ["PTASPOLY_DATABASE_URL"] = (
        f"mysql+pymysql://root:{quote(password, safe='')}@{host}:{port}/{database}?charset=utf8mb4"
    )
    get_settings.cache_clear()
    from alembic import command
    from alembic.config import Config

    from .db import get_engine

    get_engine.cache_clear()
    get_sessionmaker.cache_clear()
    print(f"rehearsal: migrating a copy of the real data ({database})")
    command.upgrade(Config(os.environ.get("ALEMBIC_CONFIG", "alembic.ini")), "head")
    print("rehearsal: migrations applied; checking every game")
    result = check_games()
    print("rehearsal: OK, the real database can be upgraded" if result == 0 else "rehearsal: FAILED")
    return result


def reset_two_factor(email: str) -> int:
    from sqlalchemy import func, select

    from .models import User
    from .services import two_factor as tf

    with get_sessionmaker()() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
        if user is None:
            print(f"No account with the e-mail {email}.", file=sys.stderr)
            return 1
        tf.switch_off(db, user)
        db.commit()
    print(f"Two-step verification is off for {email}; it can be switched on again in Settings.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="ptaspoly")
    sub = parser.add_subparsers(dest="command", required=True)
    inv = sub.add_parser("create-invite", help="create a registration invitation")
    inv.add_argument("--admin", action="store_true", help="the new account will be an administrator")
    inv.add_argument("--uses", type=int, default=1)
    inv.add_argument("--days", type=int, default=7)
    chk = sub.add_parser("check-worker", help="exit 0 if the worker heartbeat is fresh")
    chk.add_argument("--max-age", type=int, default=120)
    sub.add_parser("check-games", help="exit 1 if any saved game does not load or breaks the rules")
    sub.add_parser("rehearse", help="migrations + check-games on the rehearsal copy of the database")
    reset = sub.add_parser("reset-2fa", help="switch two-step verification off for an account")
    reset.add_argument("email")
    args = parser.parse_args()
    if args.command == "create-invite":
        create_invite(args.admin, args.uses, args.days)
    elif args.command == "check-worker":
        sys.exit(check_worker(args.max_age))
    elif args.command == "check-games":
        sys.exit(check_games())
    elif args.command == "rehearse":
        sys.exit(rehearse())
    elif args.command == "reset-2fa":
        sys.exit(reset_two_factor(args.email))


if __name__ == "__main__":
    main()
