"""renamed board icons: disco -> lamp, clover -> star (v1.10.0)

Games keep a copy of their board (games.board_snapshot). Those started before v1.10.0 still named
the old icons, which the frontend translated; now the copies say the new names and it no longer has to.
No schema change.

Revision ID: c7d9e1f3a5b8
Revises: b6c8e0a2d4f6
Create Date: 2026-12-22 16:00:00

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c7d9e1f3a5b8'
down_revision: Union[str, Sequence[str], None] = 'b6c8e0a2d4f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW = {"disco": "lamp", "clover": "star"}


def renamed(board: dict) -> bool:
    """Rename the old icons of a board in place; True if any changed."""
    changed = False
    for square in board.get("squares", []):
        if square.get("icon") in NEW:
            square["icon"] = NEW[square["icon"]]
            changed = True
    return changed


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, board_snapshot FROM games")).fetchall()
    for game_id, raw in rows:
        board = json.loads(raw) if isinstance(raw, (str, bytes)) else dict(raw or {})
        if renamed(board):
            conn.execute(sa.text("UPDATE games SET board_snapshot = :b WHERE id = :id"), {"b": json.dumps(board), "id": game_id})


def downgrade() -> None:
    """The old names are gone from the code: nothing to restore."""
