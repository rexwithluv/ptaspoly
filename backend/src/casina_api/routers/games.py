from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from casina_engine import Dice, list_boards, load_board

from ..db import get_db
from ..deps import get_dice
from ..models import Game, GameEvent, GameParticipant, User
from ..notifications.dispatcher import enqueue
from ..security import check_rate_limit, get_current_user
from ..services import auctions as auction_svc
from ..services import games as svc
from ..services import trades as trade_svc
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


class BidIn(BaseModel):
    amount: int | None = Field(default=None, ge=0, le=1_000_000)  # null = pass


class SeenIn(BaseModel):
    seq: int = Field(ge=0)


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
                "unread": svc.unread_count(db, g, me) if me and g.status != "lobby" else 0,
                "open_auctions": sum(1 for a in g.auctions if a.status == "open"),
                "incoming_trades": sum(1 for o in g.trade_offers
                                       if o.status == "pending" and me and o.to_participant_id == me.id),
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
    return svc.serialize_game(_visible_game(db, public_id, user), user, include_board=True, db=db)


@router.get("/games/{public_id}/state")
def get_state(
    public_id: str,
    since: int | None = Query(default=None, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cheap polling endpoint: 304 when nothing changed since ``since`` (the ``activity`` counter)."""
    game = _visible_game(db, public_id, user)
    if since is not None and since == game.activity:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)
    return svc.serialize_game(game, user, db=db)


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
    return {"game": svc.serialize_game(game, user, db=db), "events": [svc.serialize_event(e) for e in events]}


# ------------------------------------------------------------------ "while you were away"


@router.post("/games/{public_id}/seen", status_code=status.HTTP_204_NO_CONTENT)
def mark_seen(public_id: str, body: SeenIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _visible_game(db, public_id, user)
    me = svc.participant_of(game, user)
    if me is not None:
        latest = db.scalar(select(func.max(GameEvent.seq)).where(GameEvent.game_id == game.id)) or 0
        me.last_seen_seq = max(me.last_seen_seq, min(body.seq, latest))
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class AutopilotIn(BaseModel):
    on: bool


@router.post("/games/{public_id}/autopilot")
def set_autopilot(
    public_id: str, body: AutopilotIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    game = svc.get_game(db, public_id, lock=True)
    svc.set_autopilot(db, game, user, body.on)
    db.commit()
    db.refresh(game)
    return svc.serialize_game(game, user, db=db)


@router.post("/games/{public_id}/rematch", status_code=status.HTTP_201_CREATED)
def rematch(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """New lobby with the same settings and the same players (they can leave if they don't want to)."""
    old = _visible_game(db, public_id, user)
    if old.status != "finished" or svc.participant_of(old, user) is None:
        raise svc.error("game_not_finished", status.HTTP_409_CONFLICT)
    check_rate_limit(db, f"game:create:{user.id}", 20, 86400)
    me = svc.participant_of(old, user)
    name = old.name if old.name.endswith("(revancha)") else f"{old.name[:48]} (revancha)"
    game = svc.create_game(db, user, name, old.board_id, svc.GameSettings.model_validate(old.settings),
                           me.piece if me else None)
    for p in old.participants:
        if p.user and p.user_id != user.id:
            game.participants.append(GameParticipant(game_id=game.id, user_id=p.user_id, piece=p.piece))
            enqueue(db, p.user_id, "game_invite",
                    {"game_public_id": game.public_id, "game_name": game.name, "from_name": user.display_name},
                    f"game_invite:{game.id}:{p.user_id}", game.id)
    db.commit()
    return svc.serialize_game(game, user, include_board=True, db=db)


# ------------------------------------------------------------------ trades


@router.get("/games/{public_id}/trades")
def list_trades(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return trade_svc.list_offers(_visible_game(db, public_id, user), user)


@router.post("/games/{public_id}/trades", status_code=status.HTTP_201_CREATED)
def create_trade(
    public_id: str, body: trade_svc.TradeIn, background: BackgroundTasks,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    check_rate_limit(db, f"trade:{user.id}", 30, 3600)
    offer = trade_svc.create_offer(db, public_id, user, body)
    db.commit()
    background.add_task(dispatch_now)
    game = svc.get_game(db, public_id)
    return trade_svc.serialize_offer(offer, svc.participant_of(game, user))


@router.post("/trades/{offer_id}/accept")
def accept_trade(
    offer_id: str, background: BackgroundTasks, user: User = Depends(get_current_user),
    db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    game, offer = trade_svc.accept_offer(db, offer_id, user, dice)
    db.commit()
    background.add_task(dispatch_now)
    return {"game": svc.serialize_game(game, user, db=db), "offer": trade_svc.serialize_offer(offer, svc.participant_of(game, user))}


@router.post("/trades/{offer_id}/reject")
def reject_trade(offer_id: str, background: BackgroundTasks, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    offer = trade_svc.reject_offer(db, offer_id, user)
    db.commit()
    background.add_task(dispatch_now)
    return {"status": offer.status}


@router.post("/trades/{offer_id}/cancel")
def cancel_trade(offer_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    offer = trade_svc.cancel_offer(db, offer_id, user)
    db.commit()
    return {"status": offer.status}


# ------------------------------------------------------------------ auctions


@router.post("/games/{public_id}/auctions/{key}/bid")
def bid(
    public_id: str, key: str, body: BidIn, background: BackgroundTasks,
    user: User = Depends(get_current_user), db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    check_rate_limit(db, f"bid:{user.id}", 60, 600)
    game = auction_svc.place_bid(db, public_id, key, user, body.amount, dice)
    db.commit()
    background.add_task(dispatch_now)
    return svc.serialize_game(game, user, db=db)
