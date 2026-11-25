from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from casina_engine import Dice, list_boards, load_board

from ..db import get_db
from ..deps import get_dice
from ..models import Game, GameEvent, GameParticipant, User
from ..security import check_rate_limit, get_current_user
from ..services import games as svc
from ..settings import get_settings
from .background import dispatch_now

router = APIRouter(tags=["games"])


class CreateGameIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    board_id: str | None = Field(default=None, max_length=40)
    piece: str | None = None
    settings: svc.GameSettings = Field(default_factory=svc.GameSettings)


class JoinIn(BaseModel):
    piece: str | None = None


class ActionIn(BaseModel):
    type: str = Field(max_length=30)
    square: str | None = Field(default=None, max_length=40)
    version: int


def _visible_game(db: Session, public_id: str, user: User) -> Game:
    game = svc.get_game(db, public_id)
    # lobbies are visible to any signed-in user with the link (so they can join);
    # running games only to their players
    if game.status != "lobby" and svc.participant_of(game, user) is None:
        raise svc.error("game_not_found", status.HTTP_404_NOT_FOUND)
    return game


@router.get("/boards")
def boards(user: User = Depends(get_current_user)):
    cfg = get_settings()
    return [
        {"id": b, "name": load_board(cfg.config_dir, b).name} for b in list_boards(cfg.config_dir)
    ]


@router.get("/games")
def my_games(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Game)
        .join(GameParticipant, GameParticipant.game_id == Game.id)
        .where(GameParticipant.user_id == user.id)
        .order_by(Game.created_at.desc())
        .limit(100)
    ).all()
    result = []
    for g in rows:
        me = svc.participant_of(g, user)
        current = next((p for p in g.participants if p.id == g.current_participant_id), None)
        result.append(
            {
                "id": g.public_id,
                "name": g.name,
                "status": g.status,
                "my_turn": bool(me and g.status == "active" and g.current_participant_id == me.id),
                "turn_deadline": g.turn_deadline.isoformat() if g.turn_deadline else None,
                "turn_number": g.turn_number,
                "current_player": svc.display_name(current, user.locale) if current else None,
                "players": [svc.display_name(p, user.locale) for p in g.participants],
                "my_status": me.status if me else None,
                "winner": svc.display_name(
                    next((p for p in g.participants if p.id == g.winner_participant_id), None), user.locale
                ) if g.winner_participant_id else None,
            }
        )
    result.sort(key=lambda r: (not r["my_turn"], r["status"] != "active", r["status"] != "lobby"))
    return result


@router.post("/games", status_code=status.HTTP_201_CREATED)
def create_game(body: CreateGameIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, f"game:create:{user.id}", 20, 86400)
    game = svc.create_game(db, user, body.name, body.board_id, body.settings, body.piece)
    db.commit()
    return svc.serialize_game(game, user, include_board=True)


@router.get("/games/{public_id}")
def get_game(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.serialize_game(_visible_game(db, public_id, user), user, include_board=True)


@router.get("/games/{public_id}/state")
def get_state(
    public_id: str,
    since: int | None = Query(default=None, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cheap polling endpoint: 304 when nothing changed since ``since`` (a version number)."""
    game = _visible_game(db, public_id, user)
    if since is not None and since == game.version:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)
    return svc.serialize_game(game, user)


@router.get("/games/{public_id}/events")
def get_events(
    public_id: str,
    after: int = Query(default=0, ge=0),
    before: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _visible_game(db, public_id, user)
    stmt = select(GameEvent).where(GameEvent.game_id == game.id, GameEvent.seq > after)
    if before is not None:
        stmt = stmt.where(GameEvent.seq < before).order_by(GameEvent.seq.desc()).limit(limit)
        rows = list(reversed(db.scalars(stmt).all()))
    else:
        rows = db.scalars(stmt.order_by(GameEvent.seq).limit(limit)).all()
    return [svc.serialize_event(e) for e in rows]


@router.post("/games/{public_id}/join")
def join_game(public_id: str, body: JoinIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = svc.get_game(db, public_id, lock=True)
    svc.join_game(db, game, user, body.piece)
    db.commit()
    return svc.serialize_game(game, user, include_board=True)


@router.post("/games/{public_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_game(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = svc.get_game(db, public_id, lock=True)
    svc.leave_lobby(db, game, user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/games/{public_id}/start")
def start_game(
    public_id: str,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    dice: Dice = Depends(get_dice),
):
    game = svc.get_game(db, public_id, lock=True)
    svc.start_game(db, game, user, dice)
    db.commit()
    background.add_task(dispatch_now)
    return svc.serialize_game(game, user, include_board=True)


@router.post("/games/{public_id}/actions")
def submit_action(
    public_id: str,
    body: ActionIn,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    dice: Dice = Depends(get_dice),
):
    check_rate_limit(db, f"action:{user.id}", 120, 60)
    game, events = svc.submit_action(db, public_id, user, body.type, body.square, body.version, dice)
    db.commit()
    background.add_task(dispatch_now)
    return {"game": svc.serialize_game(game, user), "events": [svc.serialize_event(e) for e in events]}
