"""soundtrack: when each track plays (the board's own time, an auction, jail...)

Revision ID: b8d4f0a2c615
Revises: a7c3e9b1d504
Create Date: 2026-12-27 18:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'b8d4f0a2c615'
down_revision: Union[str, Sequence[str], None] = 'a7c3e9b1d504'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('soundtrack_tracks', sa.Column('moment', sa.String(20), nullable=False, server_default='game'))


def downgrade() -> None:
    op.drop_column('soundtrack_tracks', 'moment')
