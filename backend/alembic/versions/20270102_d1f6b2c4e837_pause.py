"""a running game on hold: since when

Revision ID: d1f6b2c4e837
Revises: c9e5a1b3d726
Create Date: 2027-01-02 02:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'd1f6b2c4e837'
down_revision: Union[str, Sequence[str], None] = 'c9e5a1b3d726'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('games', sa.Column('paused_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('games', 'paused_at')
