"""Bots (#250): game_participants.is_bot and bot_name, seats the server plays without an account

Revision ID: f0a2b4c6d8e1
Revises: e9f1a3b5c7d0
Create Date: 2026-12-22 23:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f0a2b4c6d8e1'
down_revision: Union[str, Sequence[str], None] = 'e9f1a3b5c7d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('game_participants', sa.Column('is_bot', sa.Boolean(), nullable=False, server_default='0'))
    op.add_column('game_participants', sa.Column('bot_name', sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column('game_participants', 'bot_name')
    op.drop_column('game_participants', 'is_bot')
