"""Admin commands.

    python -m casina_api.cli create-invite --admin --uses 1 --days 7
    python -m casina_api.cli check-worker     # liveness probe for the worker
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


def main() -> None:
    parser = argparse.ArgumentParser(prog="casina")
    sub = parser.add_subparsers(dest="command", required=True)
    inv = sub.add_parser("create-invite", help="create a registration invitation")
    inv.add_argument("--admin", action="store_true", help="the new account will be an administrator")
    inv.add_argument("--uses", type=int, default=1)
    inv.add_argument("--days", type=int, default=7)
    chk = sub.add_parser("check-worker", help="exit 0 if the worker heartbeat is fresh")
    chk.add_argument("--max-age", type=int, default=120)
    args = parser.parse_args()
    if args.command == "create-invite":
        create_invite(args.admin, args.uses, args.days)
    elif args.command == "check-worker":
        sys.exit(check_worker(args.max_age))


if __name__ == "__main__":
    main()
