"""Check that every saved game still loads and plays with the code about to be deployed.

Run by ``python -m ptaspoly_api.cli check-games`` in the backend's init containers, after the
migrations: if any game is broken the new release does not start and the previous one keeps
serving, so nobody's game is corrupted by an update.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ptaspoly_engine import Board, GameState, check_invariants

from ..models import Game
from .games import GameSettings


@dataclass
class GameProblem:
    game: str
    status: str
    problem: str


def check_game(game: Game) -> list[str]:
    try:
        GameSettings.model_validate(game.settings)
    except ValidationError as exc:
        return [f"settings do not load: {exc.errors()[0]['msg']}"]
    try:
        board = Board.model_validate(game.board_snapshot)
    except ValidationError as exc:
        return [f"board does not load: {exc.errors()[0]['msg']}"]
    if game.status == "lobby":
        return []
    if game.state is None:
        return ["started game without a state"]
    try:
        state = GameState.model_validate(game.state)
    except ValidationError as exc:
        err = exc.errors()[0]
        return [f"state does not load: {'.'.join(map(str, err['loc']))}: {err['msg']}"]
    if game.status != "active":
        return []  # finished games are only read, never played again
    problems = check_invariants(board, state)
    seats = {p.engine_id: p for p in game.participants}
    if set(seats) != {p.id for p in state.players}:
        problems.append("participants do not match the players in the state")
    elif not state.finished:
        current = seats[state.current_player.id]
        if game.current_participant_id != current.id:
            problems.append("the current turn does not match the current participant")
    open_auctions = {a.auction_key for a in game.auctions if a.status == "open"}
    if open_auctions != set(state.auctions):
        problems.append(
            f"open auctions do not match (database {sorted(open_auctions)}, state {sorted(state.auctions)})"
        )
    return problems


def check_games(db: Session) -> tuple[int, list[GameProblem]]:
    """Return how many games were checked and the problems found."""
    checked = 0
    problems: list[GameProblem] = []
    for game in db.scalars(select(Game).where(Game.status.in_(["lobby", "active", "finished"]))):
        checked += 1
        problems += [GameProblem(game.public_id, game.status, p) for p in check_game(game)]
    return checked, problems
