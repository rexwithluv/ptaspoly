"""«Perdón divino»: games.prayer_until, when God answers the prayer under way (v2.18.0)

Revision ID: e9f1a3b5c7d0
Revises: d8e0f2a4b6c9
Create Date: 2026-12-22 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e9f1a3b5c7d0'
down_revision: Union[str, Sequence[str], None] = 'd8e0f2a4b6c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('games', sa.Column('prayer_until', sa.DateTime(), nullable=True))
    op.create_index('ix_games_prayer_until', 'games', ['prayer_until'])


def downgrade() -> None:
    op.drop_index('ix_games_prayer_until', table_name='games')
    op.drop_column('games', 'prayer_until')
