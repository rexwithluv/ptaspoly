"""practice games: one person and two bots, that count for nothing

Revision ID: a8d3f0c61e57
Revises: c4e7a1d2b9f6
Create Date: 2026-12-25 12:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'a8d3f0c61e57'
down_revision: Union[str, Sequence[str], None] = 'c4e7a1d2b9f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("games", sa.Column("practice", sa.Boolean(), nullable=False, server_default="0"))


def downgrade() -> None:
    # without the column they would be games like any other, in everyone's numbers
    op.execute("UPDATE games SET status = 'abandoned', turn_deadline = NULL, reminder_at = NULL WHERE practice = 1")
    op.drop_column("games", "practice")
