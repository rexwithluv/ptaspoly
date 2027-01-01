"""reminders that the game is still here: when the last one went, and since when a seat is on autopilot

Revision ID: c9e5a1b3d726
Revises: b8d4f0a2c615
Create Date: 2027-01-01 20:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'c9e5a1b3d726'
down_revision: Union[str, Sequence[str], None] = 'b8d4f0a2c615'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('nudged_at', sa.DateTime(), nullable=True))
    op.add_column('game_participants', sa.Column('autopilot_since', sa.DateTime(), nullable=True))
    # nobody wrote down when the ones already on began: they count from today
    seats = sa.table('game_participants', sa.column('autopilot', sa.Boolean), sa.column('autopilot_since', sa.DateTime))
    now = sa.func.utc_timestamp() if op.get_bind().dialect.name in ('mysql', 'mariadb') else sa.func.current_timestamp()
    op.execute(seats.update().where(seats.c.autopilot.is_(sa.true())).values(autopilot_since=now))


def downgrade() -> None:
    op.drop_column('game_participants', 'autopilot_since')
    op.drop_column('users', 'nudged_at')
