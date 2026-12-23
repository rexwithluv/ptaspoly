"""indexes: one for the home screen, and four that repeated what a unique constraint already gives

Only indexes: no data and no column changes. Each index that goes was on the first column of a
unique constraint, which serves the same lookups (and the foreign key) by itself.

Revision ID: a4b6c8d0e2f5
Revises: f2a4c6e8b0d1
Create Date: 2026-12-23 09:00:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'a4b6c8d0e2f5'
down_revision: Union[str, Sequence[str], None] = 'f2a4c6e8b0d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

REPEATED = (
    ("ix_game_participants_game_id", "game_participants", "game_id"),
    ("ix_lobby_removals_game_id", "lobby_removals", "game_id"),
    ("ix_friendships_user_a", "friendships", "user_a"),
    ("ix_user_blocks_blocker_id", "user_blocks", "blocker_id"),
)


def upgrade() -> None:
    op.create_index("ix_game_events_game_kind", "game_events", ["game_id", "kind", "created_at"])
    for name, table, _ in REPEATED:
        op.drop_index(name, table_name=table)


def downgrade() -> None:
    for name, table, column in REPEATED:
        op.create_index(name, table, [column])
    op.drop_index("ix_game_events_game_kind", table_name="game_events")
