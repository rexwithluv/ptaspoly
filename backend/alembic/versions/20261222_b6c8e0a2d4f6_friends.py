"""friends (#26): users.friend_code, friendships and user_blocks

Revision ID: b6c8e0a2d4f6
Revises: a3d5f7b9c1e2
Create Date: 2026-12-22 01:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b6c8e0a2d4f6'
down_revision: Union[str, Sequence[str], None] = 'a3d5f7b9c1e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')


def upgrade() -> None:
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('friend_code', sa.String(12), nullable=True))
        batch.create_unique_constraint('uq_users_friend_code', ['friend_code'])
    op.create_table(
        'friendships',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('user_a', BigId, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_b', BigId, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('requested_by', BigId, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('accepted_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('user_a', 'user_b'),
    )
    op.create_index('ix_friendships_user_a', 'friendships', ['user_a'])
    op.create_index('ix_friendships_user_b', 'friendships', ['user_b'])
    op.create_table(
        'user_blocks',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('blocker_id', BigId, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('blocked_id', BigId, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('blocker_id', 'blocked_id'),
    )
    op.create_index('ix_user_blocks_blocker_id', 'user_blocks', ['blocker_id'])
    op.create_index('ix_user_blocks_blocked_id', 'user_blocks', ['blocked_id'])


def downgrade() -> None:
    op.drop_index('ix_user_blocks_blocked_id', table_name='user_blocks')
    op.drop_index('ix_user_blocks_blocker_id', table_name='user_blocks')
    op.drop_table('user_blocks')
    op.drop_index('ix_friendships_user_b', table_name='friendships')
    op.drop_index('ix_friendships_user_a', table_name='friendships')
    op.drop_table('friendships')
    with op.batch_alter_table('users') as batch:
        batch.drop_constraint('uq_users_friend_code', type_='unique')
        batch.drop_column('friend_code')
