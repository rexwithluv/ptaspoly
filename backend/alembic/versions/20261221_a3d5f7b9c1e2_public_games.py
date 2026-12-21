"""public games (#34): games.public and lobby_removals

Revision ID: a3d5f7b9c1e2
Revises: f1b8d3e5a7c2
Create Date: 2026-12-21 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3d5f7b9c1e2'
down_revision: Union[str, Sequence[str], None] = 'f1b8d3e5a7c2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')


def upgrade() -> None:
    op.add_column('games', sa.Column('public', sa.Boolean(), nullable=False, server_default='0'))
    op.create_table(
        'lobby_removals',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('game_id', BigId, sa.ForeignKey('games.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', BigId, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('game_id', 'user_id'),
    )
    op.create_index('ix_lobby_removals_game_id', 'lobby_removals', ['game_id'])


def downgrade() -> None:
    op.drop_index('ix_lobby_removals_game_id', table_name='lobby_removals')
    op.drop_table('lobby_removals')
    op.drop_column('games', 'public')
