from __future__ import annotations

import base64
import binascii
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer, selectinload

from ptaspoly_engine import Dice, list_boards, list_jails, load_board, net_worth, starting_board

from ..db import get_db, utcnow
from ..deps import get_dice
from ..models import COUNTS, AuctionRow, Game, GameEvent, GameParticipant, LobbyRemoval, TradeOfferRow, User
from ..notifications.dispatcher import enqueue
from ..security import check_rate_limit, get_current_user
from ..services import auctions as auction_svc
from ..services import bots as bots_svc
from ..services import friends as friends_svc
from ..services import games as svc
from ..services import images
from ..services import messages as messages_svc
from ..services import pause as pause_svc
from ..services import practice as practice_svc
from ..services import tone as tone_svc
from ..services import trades as trade_svc
from ..services.game_stats import game_stats
from ..services.pieces import is_free, seat_piece
from ..settings import get_settings
from .background import dispatch_now

router = APIRouter(tags=["games"])


class CreateGameIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    board_id: str | None = Field(default=None, max_length=40)
    piece: str | None = None
    settings: svc.GameSettings = Field(default_factory=svc.GameSettings)
    public: bool = False  # listed in «Find a game» (#34)
    friends: list[int] = Field(default_factory=list, max_length=5)  # friends to seat straight away (#26)
    bots: int = Field(default=0, ge=0, le=5)  # and bots (#250), like «Añadir bot» in the room


class JoinIn(BaseModel):
    piece: str | None = None


class ActionIn(BaseModel):
    type: str = Field(max_length=30)
    square: str | None = Field(default=None, max_length=40)
    choice: int | None = Field(default=None, ge=0, le=2)  # «Noche de farolas»: which streetlight
    answers: list[Literal["good", "bad"]] | None = Field(default=None, max_length=3)  # «Perdón divino»
    idol: str | None = Field(default=None, max_length=20)  # and who to pray to, at the BoyBerry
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


def _seat_bots(db: Session, game: Game, user: User, n: int) -> None:
    """Bots asked for in «Nueva partida»: after the people, so nobody is left without a seat."""
    if n:
        db.flush()
    for _ in range(n):
        bots_svc.add_bot(db, game, user)


def _jails(config_dir, board) -> list[dict]:
    """The jails to choose from on this board (#294): its own first (id null), with its two corners."""
    def corner(sq) -> dict:
        return {"icon": sq.icon, "short": sq.short or sq.name}

    own = {s.type: s for s in board.squares if s.type in ("jail", "go_to_jail")}
    out = [{"id": None, "name": own["jail"].short or own["jail"].name, "help": None,
            "tone": board.tone, "corners": [corner(own[k]) for k in ("jail", "go_to_jail") if k in own]}]
    for jail_id, j in list_jails(config_dir, board.id).items():
        out.append({"id": jail_id, "name": j.name, "help": j.help, "tone": j.tone,
                    "corners": [corner(j.jail), corner(j.go_to_jail)]})
    return out


@router.get("/boards")
def boards(user: User = Depends(get_current_user)):
    """Boards to choose from when creating a game, with enough data for a small preview."""
    cfg = get_settings()
    result = []
    for board_id in list_boards(cfg.config_dir):
        board = load_board(cfg.config_dir, board_id)
        prices = [s.price for s in board.squares if s.price]
        result.append({
            "id": board_id,
            "name": board.name,
            "default": board_id == cfg.default_board,
            "size": board.size,
            "price_min": min(prices, default=0),
            "price_max": max(prices, default=0),
            "emblem": board.emblem,
            "tone": board.tone,
            "groups": [{"id": g.id, "color": g.color, "name": g.name} for g in board.groups],
            "squares": [{"type": s.type, "group": s.group, "name": s.name} for s in board.squares],
            "jails": _jails(cfg.config_dir, board),
            "starts": board.starts,
        })
    # the default board first, then by name
    return sorted(result, key=lambda b: (not b["default"], b["name"].get("es", b["id"])))


@router.get("/boards/{board_id}")
def board_detail(board_id: str, user: User = Depends(get_current_user)):
    """One board in full for the «Boards» page: squares with their prices and rents, groups and cards.
    The same shape as a game's board, with the jail it starts with; the cards go in alphabetical order, never in a deck's order."""
    cfg = get_settings()
    if board_id not in list_boards(cfg.config_dir):
        raise svc.error("board_not_found", status.HTTP_404_NOT_FOUND)
    board = starting_board(cfg.config_dir, board_id).model_dump(mode="json")
    for deck in board["decks"].values():
        deck["cards"].sort(key=lambda c: (c["text"].get("es", ""), c["id"]))
    board["default"] = board_id == cfg.default_board
    return svc.public_board(board)


def _standing(game: Game, me) -> dict:
    """Your money and place (by net worth, among players still in) in a running game."""
    if not me or game.status != "active" or not game.state:
        return {"my_cash": None, "my_rank": None, "players_in": None}
    board, state = svc.game_board(game), svc.game_state(game)
    alive = [p for p in state.players if not p.bankrupt]
    mine = next((p for p in state.players if p.id == me.engine_id), None)
    if mine is None or mine.bankrupt:
        return {"my_cash": mine.cash if mine else None, "my_rank": None, "players_in": len(alive)}
    worth = sorted((net_worth(board, state, p.id) for p in alive), reverse=True)
    return {"my_cash": mine.cash, "my_rank": worth.index(net_worth(board, state, mine.id)) + 1, "players_in": len(alive)}


FINISHED_PAGE = 20  # finished games come in pages; lobbies and running games always all come


def _game_rows(db: Session, games: list[Game], user: User) -> list[dict]:
    """The games list. What needs counting is counted once for all the games, not game by game."""
    ids = [g.id for g in games]
    news = {
        "unread": svc.unread_counts(db, user, [g.id for g in games if g.status != "lobby"]),
        "unread_messages": messages_svc.unread_by_game(db, user, ids),
        "open_auctions": _by_game(db, select(AuctionRow.game_id, func.count()).where(
            AuctionRow.game_id.in_(ids), AuctionRow.status == "open").group_by(AuctionRow.game_id)),
        "incoming_trades": _by_game(db, select(TradeOfferRow.game_id, func.count())
            .join(GameParticipant, GameParticipant.id == TradeOfferRow.to_participant_id).where(
                TradeOfferRow.game_id.in_(ids), TradeOfferRow.status == "pending",
                GameParticipant.user_id == user.id).group_by(TradeOfferRow.game_id)),
    }
    return [_game_row(g, user, {k: v.get(g.id, 0) for k, v in news.items()}) for g in games]


def _by_game(db: Session, stmt) -> dict[int, int]:
    return {game_id: n for game_id, n in db.execute(stmt)}


def _game_row(g: Game, user: User, news: dict[str, int]) -> dict:
    me = svc.participant_of(g, user)
    current = next((p for p in g.participants if p.id == g.current_participant_id), None)
    return {
        "id": g.public_id,
        "name": g.name,
        "status": g.status,
        "my_turn": bool(me and g.status == "active" and not g.paused_at and g.current_participant_id == me.id),
        "turn_deadline": g.turn_deadline.isoformat() if g.turn_deadline and not g.paused_at else None,
        "paused": g.paused_at is not None,
        "turn_number": g.turn_number,
        "current_player": svc.display_name(current, user.locale) if current else None,
        "players": [svc.display_name(p, user.locale) for p in g.participants],
        "my_status": me.status if me else None,
        "autopilot": bool(me and me.autopilot and g.status == "active"),
        **news,
        **_standing(g, me),
        "board_colors": [grp.get("color") for grp in (g.board_snapshot or {}).get("groups", [])][:8],
        "board_emblem": svc.board_emblem(g),
        "public": bool(g.public),
        "practice": bool(g.practice),
        "winner": svc.display_name(
            next((p for p in g.participants if p.id == g.winner_participant_id), None), user.locale
        ) if g.winner_participant_id else None,
    }


# everyone's seat and account, loaded once for the whole list
PEOPLE = selectinload(Game.participants).selectinload(GameParticipant.user)


def _mine(user: User):
    # games archived by the administration (#116) leave everyone's lists
    return (
        select(Game)
        .join(GameParticipant, GameParticipant.game_id == Game.id)
        .where(GameParticipant.user_id == user.id, Game.archived_at.is_(None))
        .options(PEOPLE)
    )


def _finished_page(db: Session, user: User, offset: int, limit: int) -> list[Game]:
    return list(db.scalars(
        _mine(user).where(Game.status.in_(("finished", "abandoned")), COUNTS)
        .order_by(Game.created_at.desc(), Game.id.desc()).offset(offset).limit(limit)
        .options(defer(Game.state))  # a finished game's row does not need it
    ))


@router.get("/games")
def my_games(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every lobby and running game (never cut off, so a turn of yours is never missing) and the
    latest finished ones; older finished games come from /games/finished."""
    live = db.scalars(
        _mine(user).where(Game.status.in_(("lobby", "active"))).order_by(Game.created_at.desc()).limit(500)
    ).all()
    result = _game_rows(db, [*live, *_finished_page(db, user, 0, FINISHED_PAGE)], user)
    result.sort(key=lambda r: (not r["my_turn"], r["status"] != "active", r["status"] != "lobby"))
    return result


@router.get("/games/finished")
def my_finished_games(
    offset: int = Query(default=0, ge=0), limit: int = Query(default=FINISHED_PAGE, ge=1, le=50),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Older finished games, a page at a time ("show more" on the games list, #21)."""
    rows = _finished_page(db, user, offset, limit + 1)
    return {"games": _game_rows(db, rows[:limit], user), "more": len(rows) > limit}


@router.post("/games", status_code=status.HTTP_201_CREATED)
def create_game(body: CreateGameIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, f"game:create:{user.id}", 20, 86400)
    game = svc.create_game(db, user, body.name, body.board_id, body.settings, body.piece, public=body.public)
    if body.friends:
        db.flush()
        friends_svc.invite_to_game(db, game, user, body.friends)
    _seat_bots(db, game, user, body.bots)
    db.commit()
    return svc.serialize_game(game, user, include_board=True)


# ------------------------------------------------------------------ practice game


@router.post("/games/practice", status_code=status.HTTP_201_CREATED)
def start_practice(user: User = Depends(get_current_user), db: Session = Depends(get_db), dice: Dice = Depends(get_dice)):
    """A game to learn: you and two bots, already started. It takes the place of the one you had."""
    check_rate_limit(db, f"game:practice:{user.id}", 10, 3600)
    game = practice_svc.start(db, user, dice)
    db.commit()
    return svc.serialize_game(game, user, include_board=True, db=db)


@router.delete("/games/{public_id}/practice", status_code=status.HTTP_204_NO_CONTENT)
def leave_practice(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    practice_svc.leave(db, _visible_game(db, public_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ public rooms (#34)

PUBLIC_MAX_AGE = timedelta(days=14)  # a room nobody started in two weeks is not shown any more
PUBLIC_PAGE = 20


def _rule_marks(settings: dict) -> list[str]:
    """The optional rules worth knowing before joining (the rest are the usual ones)."""
    s = svc.GameSettings.model_validate(settings)
    r = s.rules
    marks = []
    if r.auction_mode == "off":
        marks.append("no_auctions")
    if r.streetlights:
        marks.append("streetlights")
    if r.divine_pardon:
        marks.append("divine_pardon")
    if r.limited_buildings:
        marks.append("limited_buildings")
    if r.max_rounds:
        marks.append("max_rounds")
    return marks


def _public_row(g: Game, user: User) -> dict:
    s = svc.GameSettings.model_validate(g.settings)
    creator = next((p for p in g.participants if p.user_id == g.created_by), None)
    colors = svc.player_colors(g)
    return {
        "id": g.public_id,
        "name": g.name,
        "board_id": g.board_id,
        "board_name": (g.board_snapshot or {}).get("name"),
        "board_colors": [grp.get("color") for grp in (g.board_snapshot or {}).get("groups", [])][:8],
        "board_emblem": svc.board_emblem(g),
        "tone": tone_svc.game_tone(g),
        "turn_timeout_minutes": s.turn_timeout_minutes,
        "max_players": s.max_players,
        "max_rounds": s.rules.max_rounds,
        "players": [{"name": svc.display_name(p, user.locale), "piece": p.piece, "color": colors.get(p.id) or "#8a8178",
                     "bot": p.is_bot} for p in g.participants],
        "creator": svc.display_name(creator, user.locale) if creator else None,
        "locale": creator.user.locale if creator and creator.user else None,
        "rules": _rule_marks(g.settings),
        "created_at": g.created_at.isoformat(),
    }


@router.get("/games/public")
def public_games(
    offset: int = Query(default=0, ge=0, le=1000), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Rooms anyone can join: waiting, with a free seat, recent, not yours, not one you were
    removed from and with nobody you blocked or who blocked you (#130). Newest first."""
    mine = select(GameParticipant.game_id).where(GameParticipant.user_id == user.id)
    removed = select(LobbyRemoval.game_id).where(LobbyRemoval.user_id == user.id)
    stmt = select(Game).options(PEOPLE).where(
        Game.status == "lobby", Game.public.is_(True), Game.archived_at.is_(None),
        Game.created_at >= utcnow() - PUBLIC_MAX_AGE, Game.id.not_in(mine), Game.id.not_in(removed),
    )
    if (user.ui_prefs or {}).get("hide_adult"):
        stmt = stmt.where(Game.board_id.not_in(tone_svc.adult_boards()))
    blocks = friends_svc.blocked_either_way_ids(db, user.id)
    if blocks:
        stmt = stmt.where(Game.id.not_in(select(GameParticipant.game_id).where(GameParticipant.user_id.in_(blocks))))
    rows = db.scalars(stmt.order_by(Game.created_at.desc(), Game.id.desc()).limit(300)).all()
    free = [g for g in rows if len(g.participants) < svc.GameSettings.model_validate(g.settings).max_players]
    page = free[offset:offset + PUBLIC_PAGE]
    return {"games": [_public_row(g, user) for g in page], "more": len(free) > offset + PUBLIC_PAGE,
            "joined": svc.public_lobbies_joined(db, user), "max_joined": svc.MAX_PUBLIC_LOBBIES}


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


@router.get("/games/{public_id}/stats")
def get_stats(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The numbers of this game; how the money went, only when it is over."""
    return game_stats(db, _visible_game(db, public_id, user))


@router.get("/games/{public_id}/events")
def get_events(
    public_id: str,
    after: int = Query(default=0, ge=0),
    before: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return events_page(db, _visible_game(db, public_id, user), after, before, limit)


def events_page(db: Session, game: Game, after: int, before: int | None, limit: int) -> list[dict]:
    """Events after ``after`` (oldest first), or the ``limit`` latest before ``before``."""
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
    if game.public and svc.participant_of(game, user) is None:
        check_rate_limit(db, f"game:join-public:{user.id}", 20, 86400)
        # people who blocked each other do not meet in public rooms (#130); the reason is not said
        if game.status == "lobby" and friends_svc.blocked_either_way_ids(db, user.id) & {
                p.user_id for p in game.participants}:
            raise svc.error("room_unavailable", status.HTTP_409_CONFLICT)
    svc.join_game(db, game, user, body.piece)
    db.commit()
    return svc.serialize_game(game, user, include_board=True)


class PieceIn(BaseModel):
    piece: str = Field(max_length=20)


@router.post("/games/{public_id}/piece")
def choose_piece(public_id: str, body: PieceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Another token in the room, on the boards that have their own, until the game starts."""
    game = svc.get_game(db, public_id, lock=True)
    svc.choose_piece(game, user, body.piece)
    db.commit()
    return svc.serialize_game(game, user, include_board=True, db=db)


@router.post("/games/{public_id}/participants/{participant_id}/remove", status_code=status.HTTP_204_NO_CONTENT)
def remove_participant(
    public_id: str, participant_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    game = svc.get_game(db, public_id, lock=True)
    svc.remove_from_lobby(db, game, user, participant_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/games/{public_id}/bots", status_code=status.HTTP_201_CREATED)
def add_bot(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The creator seats a bot (#250) in a free seat of the room; it goes as anyone else does,
    with «remove» (/participants/{id}/remove)."""
    game = svc.get_game(db, public_id, lock=True)
    bots_svc.add_bot(db, game, user)
    db.commit()
    return svc.serialize_game(game, user, include_board=True, db=db)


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
    game, events = svc.submit_action(
        db, public_id, user, body.type, body.square, body.version, dice, body.choice, list(body.answers or []) or None,
        body.idol,
    )
    if game.practice:  # nobody waits for the worker there: the bots play now
        events = events + practice_svc.advance(db, game, dice)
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


class MessageIn(BaseModel):
    text: str = Field(default="", max_length=2000)  # trimmed to 500 characters after cleaning
    # a picture (#253), base64: the browser shrinks it first; the server allows images.MAX_BYTES
    image: str | None = Field(default=None, max_length=4 * (images.MAX_BYTES // 3) + 262_144)


class ReadIn(BaseModel):
    id: int = Field(ge=0)


@router.get("/games/{public_id}/messages")
def get_messages(
    public_id: str,
    after: int = Query(default=0, ge=0),
    before: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _visible_game(db, public_id, user)
    return messages_svc.list_messages(db, game, user, after, before, limit)


@router.post("/games/{public_id}/messages", status_code=status.HTTP_201_CREATED)
def post_message(public_id: str, body: MessageIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _visible_game(db, public_id, user)
    picture = None
    if body.image is not None:
        if user.email_verified_at is None and get_settings().email_enabled:
            raise svc.error("confirm_for_images", status.HTTP_403_FORBIDDEN)
        try:
            picture = base64.b64decode(body.image, validate=True)
        except (binascii.Error, ValueError):
            raise svc.error("image_invalid", status.HTTP_422_UNPROCESSABLE_CONTENT) from None
    message = messages_svc.post_message(db, game, user, body.text, picture)
    db.commit()
    return messages_svc.serialize(message, svc.participant_of(game, user), messages_svc.image_of(db, message.id))


# a picture changes only by disappearing (its message deleted or hidden): the browser may keep it,
# but only for this person (private), never in a shared cache
IMAGE_CACHE = "private, max-age=86400"


@router.get("/games/{public_id}/messages/{message_id}/image")
def message_image(public_id: str, message_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The picture of a wall message (#253): only for the people seated at the table, like the wall."""
    game = _visible_game(db, public_id, user)
    picture = messages_svc.get_image(db, game, user, message_id)
    return Response(content=picture.data, media_type=picture.content_type, headers={
        "Cache-Control": IMAGE_CACHE, "Content-Disposition": "inline", "Vary": "Cookie"})


@router.delete("/games/{public_id}/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_message(public_id: str, message_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _visible_game(db, public_id, user)
    messages_svc.delete_message(db, game, user, message_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/games/{public_id}/messages/read", status_code=status.HTTP_204_NO_CONTENT)
def read_messages(public_id: str, body: ReadIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _visible_game(db, public_id, user)
    messages_svc.mark_read(db, game, user, body.id)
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


@router.post("/games/{public_id}/resume")
def resume(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A player comes back to a game on hold: it goes on, and they play their own turns."""
    game = svc.get_game(db, public_id, lock=True)
    pause_svc.resume(db, game, user)
    db.commit()
    db.refresh(game)
    return svc.serialize_game(game, user, db=db)


class RematchIn(BaseModel):
    """A rematch chosen in «Nueva partida»: name, board, rules and who comes along can change."""

    name: str = Field(min_length=1, max_length=60)
    board_id: str | None = Field(default=None, max_length=40)
    settings: svc.GameSettings = Field(default_factory=svc.GameSettings)
    public: bool = False
    invite: list[int] = Field(default_factory=list, max_length=5)  # participant ids of the old game
    friends: list[int] = Field(default_factory=list, max_length=5)  # and friends who did not play it
    bots: int = Field(default=0, ge=0, le=5)  # new bots, besides the ones of the old game picked in invite


@router.post("/games/{public_id}/rematch", status_code=status.HTTP_201_CREATED)
def rematch(public_id: str, body: RematchIn | None = None, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    """New lobby with the same players. Without a body, with the same settings too (they can leave if
    they don't want to); with one, as chosen in «Nueva partida»: the players picked, and any friends."""
    old = _visible_game(db, public_id, user)
    if old.status != "finished" or old.practice or svc.participant_of(old, user) is None:
        raise svc.error("game_not_finished", status.HTTP_409_CONFLICT)
    check_rate_limit(db, f"game:create:{user.id}", 20, 86400)
    me = svc.participant_of(old, user)
    if body is None:
        name = old.name if old.name.endswith("(revancha)") else f"{old.name[:48]} (revancha)"
        # a board that is gone (Tui, retired in v1.10.0) gives way to the default one
        board_id = old.board_id if old.board_id in list_boards(get_settings().config_dir) else None
        settings, public = svc.GameSettings.model_validate(old.settings), bool(old.public)
        if settings.jail not in list_jails(get_settings().config_dir, board_id or get_settings().default_board):
            settings = settings.model_copy(update={"jail": None})  # nor is its jail there any more
        invite = None
    else:
        # rules the old game did not have yet are not in the settings sent back: create_game gives
        # them their value for new games, as for any other new game
        name, board_id, settings, public, invite = body.name, body.board_id, body.settings, body.public, set(body.invite)
    game = svc.create_game(db, user, name, board_id, settings, None, public=public)
    # everyone keeps their token of the old game if this board has it too, else their usual one or a free one
    if me and is_free(game, me.piece):
        game.participants[0].piece = me.piece
    for p in old.participants:
        if p.user and p.user_id != user.id and (invite is None or p.id in invite):
            game.participants.append(GameParticipant(game_id=game.id, user_id=p.user_id,
                                                     piece=seat_piece(game, p.piece, p.user.piece)))
            enqueue(db, p.user_id, "game_invite",
                    {"game_public_id": game.public_id, "game_name": game.name, "from_name": user.display_name},
                    f"game_invite:{game.id}:{p.user_id}", game.id)
    bots_svc.rematch_bots(game, old, invite)  # the bots come back too (#250), before any friend takes the seat
    if body is not None and body.friends:
        db.flush()
        friends_svc.invite_to_game(db, game, user, body.friends)
    if body is not None:
        _seat_bots(db, game, user, body.bots)
    db.commit()
    return svc.serialize_game(game, user, include_board=True, db=db)


# ------------------------------------------------------------------ trades


@router.get("/games/{public_id}/trades")
def list_trades(public_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return trade_svc.list_offers(_visible_game(db, public_id, user), user)


@router.get("/games/{public_id}/trades/suggestion")
def suggest_trade(
    public_id: str, square: str = Query(max_length=64),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """A fair deal to ask for a square: only a draft for the form, nobody is told."""
    return {"offer": trade_svc.suggest_offer(_visible_game(db, public_id, user), user, square)}


@router.post("/games/{public_id}/trades", status_code=status.HTTP_201_CREATED)
def create_trade(
    public_id: str, body: trade_svc.TradeIn, background: BackgroundTasks,
    user: User = Depends(get_current_user), db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    check_rate_limit(db, f"trade:{user.id}", 30, 3600)
    offer = trade_svc.create_offer(db, public_id, user, body, dice)
    db.commit()
    background.add_task(dispatch_now)
    game = svc.get_game(db, public_id)
    return trade_svc.serialize_offer(offer, svc.participant_of(game, user), game)


@router.post("/trades/{offer_id}/accept")
def accept_trade(
    offer_id: str, background: BackgroundTasks, user: User = Depends(get_current_user),
    db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    game, offer = trade_svc.accept_offer(db, offer_id, user, dice)
    db.commit()
    background.add_task(dispatch_now)
    return {"game": svc.serialize_game(game, user, db=db),
            "offer": trade_svc.serialize_offer(offer, svc.participant_of(game, user), game)}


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
    if game.practice:
        practice_svc.advance(db, game, dice)
    db.commit()
    background.add_task(dispatch_now)
    return svc.serialize_game(game, user, db=db)
