"""What the front page shows to somebody without an account (v3): the boards, to draw them.

Only the boards that are not for adults, and only what is painted on them: no cards, no jails, no rules.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ptaspoly_engine import list_boards, starting_board

from ..db import get_db
from ..security import check_rate_limit, client_ip
from ..services import signup
from ..settings import get_settings

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/registration")
def registration(db: Session = Depends(get_db)):
    """Whether «Crear cuenta» or «Pide acceso» is the way in."""
    return {"open": signup.is_open(db)}


@router.get("/boards")
def boards(request: Request, db: Session = Depends(get_db)):
    check_rate_limit(db, f"public-boards:ip:{client_ip(request)}", 60, 600)
    db.commit()
    cfg = get_settings()
    # a board that does not say who it is for stays inside, like the ones for adults
    shown = [b for b in (starting_board(cfg.config_dir, i) for i in list_boards(cfg.config_dir)) if b.tone in ("all", "spicy")]
    return [{
        "id": b.id, "name": b.name, "voice": b.voice, "emblem": b.emblem, "tone": b.tone,
        "groups": [{"id": g.id, "name": g.name, "color": g.color} for g in b.groups],
        "squares": [s.model_dump(mode="json", include={"id", "type", "group", "name", "short", "price", "icon"})
                    for s in b.squares],
    } for b in sorted(shown, key=lambda b: (b.id != cfg.default_board, b.name.get("es", b.id)))]
