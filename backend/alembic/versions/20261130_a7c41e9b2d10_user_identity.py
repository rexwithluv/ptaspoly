"""user identity: form of address, pronouns and @username (#74)

Revision ID: a7c41e9b2d10
Revises: dccfe3dd063c
Create Date: 2026-11-30 05:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a7c41e9b2d10'
down_revision: Union[str, Sequence[str], None] = 'dccfe3dd063c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('address', sa.String(length=1), server_default='n', nullable=False))
    op.add_column('users', sa.Column('pronouns', sa.String(length=20), nullable=True))
    op.add_column('users', sa.Column('username', sa.String(length=20), nullable=True))
    op.create_unique_constraint('uq_users_username', 'users', ['username'])


def downgrade() -> None:
    op.drop_constraint('uq_users_username', 'users', type_='unique')
    op.drop_column('users', 'username')
    op.drop_column('users', 'pronouns')
    op.drop_column('users', 'address')
