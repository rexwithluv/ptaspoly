"""Game lifecycle: lobby, start, actions, timeouts and reminders.

Every state change follows the same transaction pattern:

    lock game row (SELECT ... FOR UPDATE) -> validate -> run the pure engine ->
    store new state + version+1 -> append events -> enqueue notifications -> COMMIT

Clients send the ``version`` they saw; a stale version is rejected with 409 so a
double tap, or a race with the timeout worker, can never apply an action twice.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ptaspoly_engine import (
    RULES_VERSION,
    SYSTEM_PLAYER,
    Action,
    ActionType,
    Board,
    Dice,
    Event,
    FixedDice,
    GameState,
    InvalidAction,
    Rules,
    allowed_actions,
    apply_action,
    group_builds,
    list_boards,
    list_jails,
    load_board,
    net_worth,
    new_game,
    square_actions,
    with_jail,
)
from ptaspoly_engine.building import unmortgage_cost

from ..db import utcnow
from ..i18n import t
from ..models import RUNNING, AuctionRow, Game, GameEvent, GameParticipant, LobbyRemoval, User
from ..notifications.dispatcher import enqueue
from ..settings import get_settings
from .bot_names import bot_address
from .colors import pick_distinct, too_close
from .pieces import BOARD_PIECES, fixed_color, is_free, seat_piece
from .tone import game_tone


class GameSettings(BaseModel):
    rules: Rules = Field(default_factory=Rules)
    turn_timeout_minutes: int = Field(default=24 * 60, ge=5, le=7 * 24 * 60)
    dormant_timeout_minutes: int = Field(default=60, ge=5, le=24 * 60)
    dormant_after_timeouts: int = Field(default=2, ge=1, le=10)
    reminder_at_pct: int = Field(default=75, ge=0, le=95)  # 0 disables reminders
    max_players: int = Field(default=6, ge=2, le=6)
    # phase 2
    auction_hours: int = Field(default=12, ge=1, le=7 * 24)
    trade_offer_hours: int = Field(default=48, ge=1, le=14 * 24)
    debt_minutes: int = Field(default=120, ge=5, le=24 * 60)
    # a turn that runs out puts that player on «play for me»: their next turns go by in seconds
    # instead of waiting a whole day each. Off for games created before it existed (their rules
    # do not change); create_game turns it on for new ones.
    autopilot_after_timeout: bool = False
    # «Perdón divino»: how long a prayer takes before God answers
    prayer_minutes: int = Field(default=10, ge=1, le=24 * 60)
    # the jail of this game (#294), one of config/jails.yaml; None is the board's own
    jail: str | None = Field(default=None, max_length=20)


AWAY_TURN_MINUTES = 10  # vacation mode: turns are auto-played this soon
AUTOPILOT_TURN_MINUTES = 0  # "play for me" in one game: at the worker's next round, a few seconds


def is_away(user: User | None, now: datetime | None = None) -> bool:
    return bool(user and user.away_until and user.away_until > (now or utcnow()))


def awaited_in_auctions(game: Game, now: datetime | None = None) -> set[int]:
    """Whose answer an open auction waits for (#365): everyone still in, except who is not playing
    now (on autopilot or on holiday). They can bid while it is open, but nobody answers for them,
    so waiting would leave the auction stuck until its deadline."""
    return {p.id for p in game.participants
            if p.status in ("active", "dormant") and not p.autopilot
            and (game.practice or not is_away(p.user, now))}


def not_paused(game: Game) -> None:
    """While a game is on hold nobody plays, bids or trades: first somebody says they are back."""
    if game.paused_at is not None:
        raise error("game_paused", status.HTTP_409_CONFLICT)


def bump_activity(db: Session, game: Game) -> None:
    """Signal pollers that something changed without touching the engine version."""
    db.execute(update(Game).where(Game.id == game.id).values(activity=Game.activity + 1))
    db.expire(game, ["activity"])


RULE_CHANGED = "rule_changed"  # not from the engine: the administration turned a rule on (history)


def enable_autopilot_after_timeout(db: Session, game: Game) -> bool:
    """Turn on «a turn that runs out puts you on autopilot» in a game started before it existed.
    Only the administration does it, on purpose, and the history says so for everyone. False if
    it was on already (nothing changes, nothing is said)."""
    settings = GameSettings.model_validate(game.settings)
    if settings.autopilot_after_timeout:
        return False
    game.settings = {**(game.settings or {}), "autopilot_after_timeout": True}
    last_seq = db.scalar(select(func.max(GameEvent.seq)).where(GameEvent.game_id == game.id)) or 0
    db.add(GameEvent(
        game_id=game.id, seq=last_seq + 1, turn_number=game.turn_number, participant_id=None,
        kind=RULE_CHANGED, payload={"player": None, "rule": "autopilot_after_timeout"}, auto=True, created_at=utcnow(),
    ))
    bump_activity(db, game)
    return True


def square_name(game: Game, square_id: str | None) -> dict[str, str]:
    for sq in game.board_snapshot.get("squares", []):
        if sq["id"] == square_id:
            return sq["name"]
    return {"es": square_id or "", "gl": square_id or ""}


def error(code: str, http: int = status.HTTP_400_BAD_REQUEST, **details: Any) -> HTTPException:
    return HTTPException(http, detail={"code": code, **details})


@lru_cache(maxsize=32)
def _current_emblem(board_id: str) -> str | None:
    try:
        return load_board(get_settings().config_dir, board_id).emblem
    except Exception:  # a retired board: no picture
        return None


def board_emblem(game: Game) -> str | None:
    """The picture in the middle of the game's little board. Games saved before boards had an
    emblem take the current board's (it is only a picture: no rule depends on it)."""
    return (game.board_snapshot or {}).get("emblem") or _current_emblem(game.board_id)


def public_board(board: dict[str, Any]) -> dict[str, Any]:
    """A board as the app gets it: without the surprise it may keep (Board.encounter), nor what «Nueva
    partida» starts with, which comes with the list of boards."""
    return {k: v for k, v in board.items() if k not in ("encounter", "starts")}


def game_board(game: Game) -> Board:
    return Board.model_validate(game.board_snapshot)


def game_state(game: Game) -> GameState:
    assert game.state is not None
    return GameState.model_validate(game.state)


def participant_of(game: Game, user: User) -> GameParticipant | None:
    return next((p for p in game.participants if p.user_id == user.id), None)


def _participant_by_engine_id(game: Game, engine_id: str | None) -> GameParticipant | None:
    if not engine_id:
        return None
    return next((p for p in game.participants if p.engine_id == engine_id), None)


def display_name(p: GameParticipant | None, locale: str = "es") -> str:
    if p is None:
        return "—"
    if p.is_bot:
        return p.bot_name or "bot"
    return p.user.display_name if p.user else t(locale, "retired_player")


def address_of(p: GameParticipant) -> str:
    """How texts about this player are worded (#74): their choice, or the bot's (#250)."""
    if p.is_bot:
        return bot_address(p.bot_name)
    return p.user.address if p.user else "n"


def get_game(db: Session, public_id: str, lock: bool = False) -> Game:
    stmt = select(Game).where(Game.public_id == public_id)
    if lock:
        stmt = stmt.with_for_update()
    game = db.scalar(stmt)
    if game is None:
        raise error("game_not_found", status.HTTP_404_NOT_FOUND)
    return game


# ------------------------------------------------------------------ lobby


def create_game(
    db: Session, user: User, name: str, board_id: str | None, settings: GameSettings, piece: str | None,
    public: bool = False,
) -> Game:
    cfg = get_settings()
    board_id = board_id or cfg.default_board
    if board_id not in list_boards(cfg.config_dir):
        raise error("unknown_board")
    board = load_board(cfg.config_dir, board_id)
    if settings.jail:
        jails = list_jails(cfg.config_dir, board_id)
        if settings.jail not in jails:
            raise error("unknown_jail")
        board = with_jail(board, settings.jail, jails[settings.jail])
    if "autopilot_after_timeout" not in settings.model_fields_set:
        settings = settings.model_copy(update={"autopilot_after_timeout": True})
    # a game played in one sitting («Muy rápida») cannot wait half a day for somebody's bid
    if settings.turn_timeout_minutes < 60 and "auction_hours" not in settings.model_fields_set:
        settings = settings.model_copy(update={"auction_hours": 1})
    # new games: no gifts, and God does not keep the last two waiting
    fresh = {k: True for k in ("two_sided_trades", "prayer_at_once_for_two") if k not in settings.rules.model_fields_set}
    if fresh:
        settings = settings.model_copy(update={"rules": settings.rules.model_copy(update=fresh)})
    game = Game(
        public_id=secrets.token_urlsafe(9),
        name=name.strip()[:60],
        created_by=user.id,
        status="lobby",
        board_id=board_id,
        board_snapshot=board.model_dump(mode="json", exclude={"starts"}),
        settings=settings.model_dump(mode="json"),
        public=public,
    )
    db.add(game)
    db.flush()
    _add_participant(db, game, user, piece)
    return game


def _add_participant(db: Session, game: Game, user: User, piece: str | None) -> GameParticipant:
    if piece is not None and not is_free(game, piece):
        raise error("piece_unavailable")
    piece = piece or seat_piece(game, user.piece)
    if piece is None:  # pragma: no cover - more tokens than seats
        raise error("game_full", status.HTTP_409_CONFLICT)
    participant = GameParticipant(game_id=game.id, user_id=user.id, piece=piece)
    game.participants.append(participant)
    db.flush()
    return participant


def join_game(db: Session, game: Game, user: User, piece: str | None) -> GameParticipant:
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    if participant_of(game, user):
        raise error("already_joined", status.HTTP_409_CONFLICT)
    if db.scalar(select(LobbyRemoval.id).where(LobbyRemoval.game_id == game.id, LobbyRemoval.user_id == user.id)):
        raise error("removed_from_room", status.HTTP_403_FORBIDDEN)
    max_players = GameSettings.model_validate(game.settings).max_players
    if len(game.participants) >= max_players:
        raise error("game_full", status.HTTP_409_CONFLICT)
    if game.public and public_lobbies_joined(db, user) >= MAX_PUBLIC_LOBBIES:
        raise error("too_many_public_rooms", status.HTTP_409_CONFLICT, max=MAX_PUBLIC_LOBBIES)
    participant = _add_participant(db, game, user, piece)
    game.version += 1
    game.activity = (game.activity or 0) + 1  # the lobby updates live for everyone waiting
    return participant


def choose_piece(game: Game, user: User, piece: str) -> None:
    """Swap your token in the room, on a board with tokens of its own, until the game starts."""
    me = participant_of(game, user)
    if me is None:
        raise error("not_in_game", status.HTTP_403_FORBIDDEN)
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    if piece == me.piece:
        return
    if game.board_id not in BOARD_PIECES or not is_free(game, piece):
        raise error("piece_unavailable", status.HTTP_409_CONFLICT)
    me.piece = piece
    game.version += 1
    game.activity = (game.activity or 0) + 1  # everyone waiting sees it


MAX_PUBLIC_LOBBIES = 5  # public rooms (#34) someone else created that you wait in at the same time


def public_lobbies_joined(db: Session, user: User) -> int:
    return int(db.scalar(
        select(func.count()).select_from(GameParticipant).join(Game, Game.id == GameParticipant.game_id).where(
            GameParticipant.user_id == user.id, Game.status == "lobby", Game.public.is_(True),
            (Game.created_by.is_(None)) | (Game.created_by != user.id),
        )
    ) or 0)


def remove_from_lobby(db: Session, game: Game, user: User, participant_id: int) -> None:
    """The creator takes someone out of the room before it starts (#34); they cannot join again."""
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    if game.created_by != user.id:
        raise error("only_creator_can_remove", status.HTTP_403_FORBIDDEN)
    target = next((p for p in game.participants if p.id == participant_id), None)
    if target is None:
        raise error("not_in_game", status.HTTP_404_NOT_FOUND)
    if target.user_id == user.id:
        raise error("cannot_remove_yourself")
    game.participants.remove(target)
    if target.user_id is not None:
        db.add(LobbyRemoval(game_id=game.id, user_id=target.user_id))
    game.version += 1
    game.activity = (game.activity or 0) + 1


def leave_lobby(db: Session, game: Game, user: User) -> None:
    participant = participant_of(game, user)
    if participant is None:
        raise error("not_in_game", status.HTTP_403_FORBIDDEN)
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    game.participants.remove(participant)
    game.version += 1
    game.activity = (game.activity or 0) + 1
    people = [p for p in game.participants if not p.is_bot]
    if not people:  # bots do not wait in a room on their own
        db.delete(game)
    elif game.created_by == user.id:
        game.created_by = people[0].user_id


def start_game(db: Session, game: Game, user: User | None, dice: Dice) -> list[GameEvent]:
    """``user`` has to be who created the room; without one, the administration starts it."""
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    if user is not None and game.created_by != user.id:
        raise error("only_creator_can_start", status.HTTP_403_FORBIDDEN)
    if len(game.participants) < 2:
        raise error("not_enough_players")
    settings = GameSettings.model_validate(game.settings)
    board = game_board(game)
    # new games get the current rules; running ones keep the version they started with
    rules = settings.rules.model_copy(update={"rules_version": RULES_VERSION})
    result = new_game(board, [p.engine_id for p in game.participants], rules, dice)
    for seat, player in enumerate(result.state.players):
        p = _participant_by_engine_id(game, player.id)
        assert p is not None
        p.seat = seat
    now = utcnow()
    game.status = "active"
    game.started_at = now
    events = _persist(db, game, result.state, result.events, auto=False, previous_turn=0)
    for p in game.participants:
        # whoever starts gets a "your turn" notification instead
        if p.user_id and p.id != game.current_participant_id:
            enqueue(db, p.user_id, "game_started", _note_payload(game),
                    f"game_started:{game.id}:{p.user_id}", game.id)
    return events


# ------------------------------------------------------------------ actions


def submit_action(
    db: Session,
    public_id: str,
    user: User,
    action_type: str,
    square: str | None,
    expected_version: int,
    dice: Dice,
    choice: int | None = None,
    answers: list[str] | None = None,
    idol: str | None = None,
) -> tuple[Game, list[GameEvent]]:
    game = get_game(db, public_id, lock=True)
    if game.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    participant = participant_of(game, user)
    if participant is None:
        raise error("not_in_game", status.HTTP_403_FORBIDDEN)
    not_paused(game)
    if expected_version != game.version:
        raise error("stale_version", status.HTTP_409_CONFLICT, version=game.version)
    try:
        type_ = ActionType(action_type)
    except ValueError:
        raise error("unknown_action") from None
    if type_ in (ActionType.TIMEOUT, ActionType.END_GAME, ActionType.RESOLVE_PRAYER):
        raise error("unknown_action")

    state = game_state(game)
    previous_turn = state.turn_number
    try:
        result = apply_action(
            game_board(game), state,
            Action(type=type_, player=participant.engine_id, square=square, choice=choice, answers=answers, idol=idol),
            dice,
        )
    except InvalidAction as exc:
        raise error(exc.code, status.HTTP_422_UNPROCESSABLE_CONTENT, **exc.details) from None

    if type_ == ActionType.RESIGN:
        participant.status = "left"
    elif participant.consecutive_timeouts or participant.status == "dormant":
        participant.consecutive_timeouts = 0
        if participant.status == "dormant":
            participant.status = "active"
            if game.current_participant_id == participant.id and game.turn_started_at:
                settings = GameSettings.model_validate(game.settings)
                game.turn_deadline = game.turn_started_at + timedelta(minutes=settings.turn_timeout_minutes)
    events = _persist(db, game, result.state, result.events, auto=False, previous_turn=previous_turn)
    return game, events


def run_timeouts(db: Session, dice: Dice, now: datetime | None = None, limit: int = 20) -> int:
    """Auto-play expired turns. Rows locked by a player who is acting right now are skipped."""
    now = now or utcnow()
    games = list(
        db.scalars(
            select(Game)
            .where(RUNNING, Game.turn_deadline <= now)
            .order_by(Game.turn_deadline)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for game in games:
        timeout_turn(db, game, dice)
    db.commit()
    return len(games)


def timeout_turn(db: Session, game: Game, dice: Dice) -> list[GameEvent]:
    """Play the current turn as if it had expired (the caller holds the row lock). Used by the
    worker when the deadline passes and by the administration's «pass turn» (#116): both count
    as a timeout of that player."""
    state = game_state(game)
    current = _participant_by_engine_id(game, state.current_player.id)
    if current is None:  # pragma: no cover - defensive
        return []
    if current.is_bot:  # a bot's turn (#250) is never a timeout: it plays it, at once
        from .bots import play_turn  # noqa: PLC0415 - bots imports this module

        return play_turn(db, game, dice)
    settings = GameSettings.model_validate(game.settings)
    result = apply_action(
        game_board(game), state, Action(type=ActionType.TIMEOUT, player=current.engine_id), dice
    )
    if not current.autopilot:  # asked for it: not a sign of having left
        current.consecutive_timeouts += 1
        if settings.autopilot_after_timeout and current.status in ("active", "dormant"):
            # the bank keeps playing for them, quickly, until they turn it off; the count of
            # timeouts above stays, so the page can say why it is on (autopilot_reason)
            current.autopilot = True
            current.autopilot_since = utcnow()
            if current.status == "dormant":
                current.status = "active"
        elif current.consecutive_timeouts >= settings.dormant_after_timeouts and current.status == "active":
            current.status = "dormant"
    return _persist(db, game, result.state, result.events, auto=True, previous_turn=state.turn_number)


def end_game(db: Session, game: Game, dice: Dice, reason: str = "ended_by_admin") -> list[GameEvent]:
    """End a running game now, by the administration (#116) or with only bots left: the richest wins, everyone is told."""
    state = game_state(game)
    result = apply_action(game_board(game), state, Action(type=ActionType.END_GAME, player=SYSTEM_PLAYER, reason=reason), dice)
    return _persist(db, game, result.state, result.events, auto=True, previous_turn=state.turn_number)


def set_autopilot(db: Session, game: Game, user: User, on: bool) -> None:
    """Let the server play this player's turns soon after they start, without leaving the game."""
    me = participant_of(game, user)
    if me is None:
        raise error("not_in_game", status.HTTP_403_FORBIDDEN)
    if game.status != "active" or me.status in ("bankrupt", "left"):
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    if game.paused_at is not None:
        if on:
            raise error("game_paused", status.HTTP_409_CONFLICT)
        from .pause import resume  # noqa: PLC0415 - pause imports this module

        resume(db, game, user)  # taking the turns back is coming back
        return
    if me.autopilot == on:
        return
    me.autopilot = on
    me.autopilot_since = utcnow() if on else None
    me.consecutive_timeouts = 0  # asked for (or taken back) by hand: not because a turn ran out
    if on and me.status == "dormant":
        me.status = "active"
    if game.current_participant_id == me.id:
        now = utcnow()
        if on:
            deadline = now + timedelta(minutes=AUTOPILOT_TURN_MINUTES)
            if game.turn_deadline is None or game.turn_deadline > deadline:
                game.turn_deadline = deadline
            game.reminder_at = None
        else:
            settings = GameSettings.model_validate(game.settings)
            game.turn_deadline = None if game.practice else now + timedelta(minutes=settings.turn_timeout_minutes)
    game.activity = (game.activity or 0) + 1


def send_reminders(db: Session, now: datetime | None = None, limit: int = 50) -> int:
    now = now or utcnow()
    games = list(
        db.scalars(
            select(Game)
            .where(RUNNING, Game.reminder_at <= now)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for game in games:
        current = next((p for p in game.participants if p.id == game.current_participant_id), None)
        if current and current.user_id and game.turn_deadline:
            left = (game.turn_deadline - now).total_seconds() / 60
            hours, minutes = max(1, round(left / 60)), max(1, round(left))
            enqueue(
                db, current.user_id, "turn_reminder", _note_payload(game, hours=hours, minutes=minutes),
                f"turn_reminder:{game.id}:{game.turn_number}", game.id,
            )
        game.reminder_at = None
    db.commit()
    return len(games)


def resign_everywhere(db: Session, user: User, dice: Dice) -> None:
    """Used when an account is deleted: leave lobbies and resign from running games."""
    from .bots import humans_in  # noqa: PLC0415 - these import this module
    from .pause import move_dates  # noqa: PLC0415
    from .retention import delete_games, practice_of  # noqa: PLC0415 - only here

    delete_games(db, practice_of(db, user.id))
    rows = db.scalars(select(GameParticipant).where(GameParticipant.user_id == user.id)).all()
    for participant in rows:
        game = get_game(db, participant.game.public_id, lock=True)
        if game.status == "lobby":
            leave_lobby(db, game, user)
        elif game.status == "active" and participant.status not in ("bankrupt", "left"):
            on_hold = game.paused_at is not None
            if on_hold:
                move_dates(game, utcnow())
            state = game_state(game)
            result = apply_action(
                game_board(game), state, Action(type=ActionType.RESIGN, player=participant.engine_id), dice
            )
            participant.status = "left"
            _persist(db, game, result.state, result.events, auto=False, previous_turn=state.turn_number)
            if on_hold and game.status == "active" and humans_in(game):  # the others have not come back yet
                game.paused_at = utcnow()
    db.flush()


# ------------------------------------------------------------------ persistence


def _note_payload(game: Game, **extra: Any) -> dict[str, Any]:
    return {
        "game_public_id": game.public_id,
        "game_name": game.name,
        "deadline": game.turn_deadline.isoformat() if game.turn_deadline else None,
        **extra,
    }


def _persist(
    db: Session,
    game: Game,
    state: GameState,
    engine_events: list[Event],
    auto: bool,
    previous_turn: int,
) -> list[GameEvent]:
    now = utcnow()
    settings = GameSettings.model_validate(game.settings)
    if state.prayer is not None and state.prayer.status == "praying":
        # «Perdón divino»: the engine has no clock; the server says when God answers
        if game.prayer_until is None:
            game.prayer_until = now + timedelta(minutes=settings.prayer_minutes)
        state.prayer.until = game.prayer_until.isoformat() + "Z"
    else:
        game.prayer_until = None
    game.state = state.model_dump(mode="json")
    game.version += 1
    game.activity = (game.activity or 0) + 1
    game.turn_number = state.turn_number

    last_seq = db.scalar(select(func.max(GameEvent.seq)).where(GameEvent.game_id == game.id)) or 0
    stored: list[GameEvent] = []
    for i, ev in enumerate(engine_events, start=1):
        p = _participant_by_engine_id(game, ev.player)
        row = GameEvent(
            game_id=game.id,
            seq=last_seq + i,
            turn_number=state.turn_number,
            participant_id=p.id if p else None,
            kind=ev.kind,
            payload={"player": ev.player, **ev.data},
            auto=auto,
            created_at=now,
        )
        db.add(row)
        stored.append(row)

    for player in state.players:
        p = _participant_by_engine_id(game, player.id)
        if p and player.bankrupt and p.status not in ("bankrupt", "left"):
            p.status = "bankrupt"
        if p and player.bankrupt:
            _close_offers_of(db, game, p, "player_out")

    _handle_side_effects(db, game, state, engine_events, settings, now)

    if state.finished:
        game.status = "finished"
        game.finished_at = now
        game.paused_at = None
        game.turn_deadline = None
        game.reminder_at = None
        game.current_participant_id = None
        winner = _participant_by_engine_id(game, state.winner)
        game.winner_participant_id = winner.id if winner else None
        for auction in game.auctions:
            if auction.status == "open":
                auction.status = "cancelled"
                auction.resolved_at = now
        for offer in game.trade_offers:
            if offer.status == "pending":
                offer.status, offer.status_reason, offer.resolved_at = "cancelled", "game_finished", now
        for p in game.participants:
            if p.user_id:
                enqueue(
                    db, p.user_id, "game_finished",
                    _note_payload(game, winner_name=display_name(winner, p.user.locale if p.user else "es")),
                    f"game_finished:{game.id}:{p.user_id}", game.id,
                )
        refresh_side_tables(db, game)
        return stored

    current = _participant_by_engine_id(game, state.current_player.id)
    assert current is not None
    if state.turn_number != previous_turn or game.current_participant_id != current.id:
        away = is_away(current.user, now) or current.autopilot or current.is_bot
        if current.autopilot or current.is_bot:  # bots play at the worker's next round
            minutes = AUTOPILOT_TURN_MINUTES
        elif away:
            minutes = AWAY_TURN_MINUTES
        elif current.status == "dormant":
            minutes = settings.dormant_timeout_minutes
        else:
            minutes = settings.turn_timeout_minutes
        game.current_participant_id = current.id
        game.turn_started_at = now
        game.turn_deadline = now + timedelta(minutes=minutes)
        game.reminder_at = (
            now + timedelta(minutes=minutes * settings.reminder_at_pct / 100)
            if settings.reminder_at_pct and current.status != "dormant" and not away
            else None
        )
        if game.practice and not current.autopilot and not current.is_bot:  # no clock: it waits as long as it takes
            game.turn_deadline = game.reminder_at = None
        if current.user_id and not away:
            enqueue(
                db, current.user_id, "your_turn", _note_payload(game),
                f"your_turn:{game.id}:{state.turn_number}", game.id,
            )
    if any(ev.kind in ("debt_pending", "streetlights_offered", "prayer_offered") for ev in engine_events) \
            and game.turn_deadline:
        # a short deadline to choose what to sell (or a streetlight); afterwards the server does it
        game.turn_deadline = min(game.turn_deadline, now + timedelta(minutes=settings.debt_minutes))
        game.reminder_at = None
    db.flush()
    refresh_side_tables(db, game)
    return stored


def refresh_side_tables(db: Session, game: Game) -> None:
    """Auction and trade collections are view-only; reload them after changes."""
    db.flush()
    db.expire(game, ["auctions", "trade_offers"])


def _handle_side_effects(
    db: Session, game: Game, state: GameState, engine_events: list[Event], settings: GameSettings, now: datetime
) -> None:
    """Wall-clock rows and notifications that follow from engine events."""
    for ev in engine_events:
        if ev.kind == "auction_opened":
            opener = _participant_by_engine_id(game, ev.player)
            auction = AuctionRow(
                game_id=game.id,
                auction_key=ev.data["auction"],
                square=ev.data["square"],
                opened_by_participant_id=opener.id if opener else None,
                ends_at=now + timedelta(hours=settings.auction_hours),
                created_at=now,
            )
            db.add(auction)
            for p in game.participants:
                if p.user_id and p.status in ("active", "dormant") and p is not opener:
                    enqueue(
                        db, p.user_id, "auction_opened",
                        _note_payload(game, square_name=square_name(game, ev.data["square"]),
                                      ends_at=auction.ends_at.isoformat()),
                        f"auction_opened:{game.id}:{ev.data['auction']}:{p.user_id}", game.id,
                    )
        elif ev.kind == "auction_won":
            winner = _participant_by_engine_id(game, ev.player)
            if winner and winner.user_id:
                enqueue(
                    db, winner.user_id, "auction_won",
                    _note_payload(game, square_name=square_name(game, ev.data["square"]), price=ev.data["price"]),
                    f"auction_won:{game.id}:{ev.data['auction']}", game.id,
                )


def _close_offers_of(db: Session, game: Game, participant: GameParticipant, reason: str) -> None:
    now = utcnow()
    for offer in game.trade_offers:
        if offer.status == "pending" and participant.id in (offer.from_participant_id, offer.to_participant_id):
            offer.status, offer.status_reason, offer.resolved_at = "invalid", reason, now


# ------------------------------------------------------------------ serialization


DEFAULT_AVATARS = {"#5b7a3a", "#366c29"}


def player_colors(game: Game) -> dict[int, str]:
    """Each player's own colour, unless it looks too much like the colour of someone earlier in seat
    order (also for colour-blind players, #75): then the first palette colour that stands apart.
    Whoever chose a colour goes first, then whoever did not, and the bots take what is left (#449).
    On a board with tokens of its own, the colour comes with the token."""
    used: list[str] = []
    colors: dict[int, str] = {}

    def wish(p: GameParticipant) -> str | None:
        """The colour they chose; None for a bot or whoever keeps the default one."""
        color = (p.user.avatar_color if p.user else "#8a8178").lower()
        return None if p.is_bot or color in DEFAULT_AVATARS else color

    ordered = sorted(game.participants, key=lambda p: (p.is_bot, wish(p) is None, p.seat if p.seat is not None else 99, p.id))
    for p in ordered:
        if fixed := fixed_color(game.board_id, p.piece):
            colors[p.id] = fixed
            continue
        wanted = wish(p)
        if wanted is None or too_close(wanted, used):
            wanted = pick_distinct(used)
        used.append(wanted)
        colors[p.id] = wanted
    return colors


def serialize_participant(
    p: GameParticipant, viewer: User, game: Game, colors: dict[int, str] | None = None
) -> dict[str, Any]:
    return {
        "id": p.id,
        "engine_id": p.engine_id,
        "name": display_name(p, viewer.locale),
        "address": address_of(p),
        "pronouns": p.user.pronouns if p.user else None,
        "username": p.user.username if p.user else None,
        "piece": p.piece,
        "color": (colors or {}).get(p.id) or (p.user.avatar_color if p.user else "#8a8178"),
        "seat": p.seat,
        "status": p.status,
        "autopilot": p.autopilot,
        # why the bank plays for them: they asked, or a turn of theirs ran out
        "autopilot_reason": ("timeout" if p.consecutive_timeouts else "asked") if p.autopilot else None,
        "is_me": p.user_id == viewer.id,
        "is_creator": p.user_id is not None and p.user_id == game.created_by,
        "gone": p.user is None and not p.is_bot,  # the account was deleted: nobody to invite to a rematch
        "is_bot": p.is_bot,
    }


def public_state(game: Game) -> dict[str, Any] | None:
    if game.state is None:
        return None
    state = dict(game.state)
    # deck order is secret; only expose how many cards each deck has
    state["decks"] = {k: {"size": len(v["order"])} for k, v in state.get("decks", {}).items()}
    return state


def serialize_auction(auction: AuctionRow, game: Game, me: GameParticipant | None) -> dict[str, Any]:
    state = game.state or {}
    engine_auction = state.get("auctions", {}).get(auction.auction_key, {})
    mine = next((b for b in auction.bids if me and b.participant_id == me.id), None)
    responded = [b.participant_id for b in auction.bids]
    data: dict[str, Any] = {
        "key": auction.auction_key,
        "square": auction.square,
        "status": auction.status,
        "min_bid": engine_auction.get("min_bid"),
        "ends_at": auction.ends_at.isoformat(),
        "opened_by": auction.opened_by_participant_id,
        # sealed: everyone sees who has answered, never the amounts
        "responded": responded,
        "total": len(awaited_in_auctions(game) | set(responded)),  # it closes when all of these have answered
        "my_bid": None if mine is None else {"amount": mine.amount},
    }
    if auction.status == "resolved":
        data.update(winner=auction.winner_participant_id, price=auction.price)
    return data


def liquidation_preview(board: Board, state: GameState, player_id: str) -> dict[str, Any] | None:
    """Exactly what «Que lo haga el banco» would do now: the engine's own automatic liquidation,
    run on a copy of the game (apply_action never touches the state it is given). Steps in order
    (mortgage / sell a building), what it raises, and either the cash left and what getting the
    mortgages back will cost, or how much is still missing (bankruptcy)."""
    debt = state.debt
    if debt is None or state.current_player.id != player_id:
        return None
    before = state.player(player_id).cash
    try:
        # paying a debt never rolls the dice: an empty FixedDice would raise if it ever did
        result = apply_action(board, state, Action(type=ActionType.AUTO_LIQUIDATE, player=player_id), FixedDice([]))
    except (InvalidAction, AssertionError):
        return None
    steps: list[dict[str, Any]] = []
    bankrupt = False
    for ev in result.events:
        if ev.player != player_id:
            continue
        if ev.kind == "mortgaged":
            steps.append({"kind": "mortgage", "square": ev.data["square"], "amount": ev.data["amount"]})
        elif ev.kind == "building_sold":
            steps.append({"kind": "sell", "square": ev.data["square"], "amount": ev.data["refund"], "level": ev.data["level"]})
        elif ev.kind == "bankrupt":
            bankrupt = True
    raised = sum(s["amount"] for s in steps)
    mortgaged = [s["square"] for s in steps if s["kind"] == "mortgage"]
    after = result.state.player(player_id)
    return {
        "debt": debt.amount,
        "creditor": debt.creditor,
        "cash": before,
        "steps": steps,
        "raised": raised,
        "bankrupt": bankrupt,
        # bankrupt: what is missing even after selling and mortgaging everything
        "short": max(0, debt.amount - before - raised) if bankrupt else 0,
        "left": 0 if bankrupt else after.cash,
        "mortgaged": mortgaged,
        "unmortgage_cost": 0 if bankrupt else sum(unmortgage_cost(board, result.state, sid) for sid in mortgaged),
    }


def serialize_game(
    game: Game, viewer: User, include_board: bool = False, db: Session | None = None, spectator: bool = False
) -> dict[str, Any]:
    # a spectator (the administration, #116) sees what any outsider would, even in their own game:
    # no actions, no own bids, no trades
    me = None if spectator else participant_of(game, viewer)
    allowed: list[str] = []
    sq_actions: dict[str, list[str]] = {}
    builds: dict[str, dict[str, Any]] = {}
    preview: dict[str, Any] | None = None
    if game.status == "active" and me is not None and game.paused_at is None:
        board, state = game_board(game), game_state(game)
        allowed = allowed_actions(board, state, me.engine_id)
        sq_actions = square_actions(board, state, me.engine_id)
        builds = group_builds(board, state, me.engine_id)
        if "auto_liquidate" in allowed:
            preview = liquidation_preview(board, state, me.engine_id)
    colors = player_colors(game)
    data: dict[str, Any] = {
        "id": game.public_id,
        "name": game.name,
        "status": game.status,
        "version": game.version,
        "board_id": game.board_id,
        "settings": game.settings,
        "created_at": game.created_at.isoformat(),
        "started_at": game.started_at.isoformat() if game.started_at else None,
        "finished_at": game.finished_at.isoformat() if game.finished_at else None,
        "turn_number": game.turn_number,
        # on hold there is no deadline to show, nor is it anybody's turn to play
        "turn_deadline": game.turn_deadline.isoformat() if game.turn_deadline and not game.paused_at else None,
        "paused_at": game.paused_at.isoformat() if game.paused_at else None,
        "current_participant_id": game.current_participant_id,
        "winner_participant_id": game.winner_participant_id,
        "participants": [
            {**serialize_participant(p, viewer, game, colors), **({"is_me": False} if spectator else {})}
            for p in game.participants
        ],
        "me": me.id if me else None,
        "my_turn": bool(me and game.status == "active" and not game.paused_at and game.current_participant_id == me.id),
        "allowed_actions": allowed,
        "square_actions": sq_actions,
        # one level more in a whole group, with a single button (#323)
        "group_builds": builds,
        # when you owe money: exactly what the bank would do for you (the debt card shows it)
        "liquidation_preview": preview,
        "state": public_state(game),
        "activity": game.activity,
        "auctions": [serialize_auction(a, game, me) for a in game.auctions if a.status == "open"],
        "trades_pending": {
            "incoming": sum(1 for o in game.trade_offers
                            if o.status == "pending" and me and o.to_participant_id == me.id),
            "outgoing": sum(1 for o in game.trade_offers
                            if o.status == "pending" and me and o.from_participant_id == me.id),
        },
        "last_seen_seq": me.last_seen_seq if me else 0,
        "spectator": spectator,
        "archived_at": game.archived_at.isoformat() if game.archived_at else None,
        "public": bool(game.public),
        "practice": bool(game.practice),
        "tone": game_tone(game),
        # in the room, on a board with tokens of its own: the ones to choose from
        "pieces": [{"piece": k, "color": c} for k, c in BOARD_PIECES.get(game.board_id, {}).items()]
        if game.status == "lobby" else [],
    }
    if db is not None and me is not None:
        # which of the others are already your friends, by the id your friends list gives them (nobody
        # else's id is shown): their name opens their profile, and «Revancha» does not offer them twice
        from .friends import friend_ids

        mine = friend_ids(db, viewer.id)
        for p, row in zip(game.participants, data["participants"], strict=True):
            if p.user_id in mine:
                row["friend_id"] = p.user_id
    if db is not None:
        latest = db.scalar(select(func.max(GameEvent.seq)).where(GameEvent.game_id == game.id)) or 0
        data["latest_seq"] = latest
        data["unread"] = unread_count(db, game, me) if me else 0
        from .messages import unread_messages  # noqa: PLC0415 - messages imports this module

        data["unread_messages"] = unread_messages(db, game, me) if me else 0
        if game.status == "finished":
            data["standings"] = final_standings(db, game)
    if include_board:
        data["board"] = public_board(game.board_snapshot)
    return data


def final_standings(db: Session, game: Game) -> dict[str, Any]:
    """How a finished game ended: everybody's place and what they had left (v3).

    Worked out from the last state and the events, so it is there for games of any age. First the winner,
    then whoever was still in by what they had, and the ones who went out from the last to the first."""
    board, state = game_board(game), game_state(game)
    seats = {p.engine_id: p for p in game.participants}
    reason: str | None = None
    outs: list[int] = []
    resigned: set[int] = set()
    for kind, who, payload in db.execute(
        select(GameEvent.kind, GameEvent.participant_id, GameEvent.payload)
        .where(GameEvent.game_id == game.id, GameEvent.kind.in_(("bankrupt", "resigned", "game_finished")))
        .order_by(GameEvent.seq)
    ):
        if kind == "game_finished":
            reason = payload.get("reason")
        elif kind == "resigned":
            resigned.add(who)
        elif who not in outs:
            outs.append(who)
    worth = {seats[p.id].id: net_worth(board, state, p.id) for p in state.players if not p.bankrupt and p.id in seats}
    if reason == "ended_by_admin" and all(p.is_bot for p in game.participants if p.id in worth):
        reason = "only_bots"  # games that ended by themselves up to v3.4.0 were saved as the administration's
    winner = game.winner_participant_id
    rows = [{
        "participant_id": pid,
        # the winner first, whatever they had; the others share a place when they had the same
        "place": 1 if pid == winner else max(2 if winner else 1, 1 + sum(v > have for v in worth.values())),
        "worth": have, "out": None,
    } for pid, have in worth.items()]
    rows.sort(key=lambda r: (r["place"], -r["worth"]))
    gone = [seats[p.id].id for p in state.players if p.bankrupt and p.id in seats]
    gone.sort(key=lambda pid: outs.index(pid) if pid in outs else -1, reverse=True)
    rows += [{"participant_id": pid, "place": len(rows) + i, "worth": 0,
              "out": "resigned" if pid in resigned else "bankrupt"} for i, pid in enumerate(gone, 1)]
    # past the last round, the state already counts the one that is not played
    return {"reason": reason, "round": min(state.round, state.rules.max_rounds or state.round), "rows": rows}


def _worth_telling(me_id: Any):
    """Events that count as news for a seat: not its own, nor the ones that say nothing by themselves."""
    return (
        (GameEvent.participant_id.is_(None)) | (GameEvent.participant_id != me_id)
    ) & GameEvent.kind.notin_(("can_buy", "moved", "turn_started"))


def unread_count(db: Session, game: Game, me: GameParticipant) -> int:
    """Events since you last looked, excluding your own."""
    return db.scalar(
        select(func.count()).select_from(GameEvent).where(
            GameEvent.game_id == game.id, GameEvent.seq > me.last_seen_seq, _worth_telling(me.id),
        )
    ) or 0


def unread_counts(db: Session, user: User, game_ids: list[int]) -> dict[int, int]:
    """`unread_count` for many games at once, by game id (a game with nothing new is missing)."""
    if not game_ids:
        return {}
    return {game_id: n for game_id, n in db.execute(
        select(GameEvent.game_id, func.count())
        .join(GameParticipant, GameParticipant.game_id == GameEvent.game_id)
        .where(
            GameParticipant.user_id == user.id, GameParticipant.game_id.in_(game_ids),
            GameEvent.seq > GameParticipant.last_seen_seq, _worth_telling(GameParticipant.id),
        )
        .group_by(GameEvent.game_id)
    )}


def serialize_event(e: GameEvent) -> dict[str, Any]:
    return {
        "seq": e.seq,
        "turn": e.turn_number,
        "kind": e.kind,
        "player": e.payload.get("player"),
        "data": {k: v for k, v in e.payload.items() if k != "player"},
        "auto": e.auto,
        "at": e.created_at.isoformat(),
    }
