"""user last_paper_date: "O Xornal" once a day on the home screen (#78)

Revision ID: c3e8f1a90b27
Revises: a7c41e9b2d10
Create Date: 2026-11-30 12:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3e8f1a90b27'
down_revision: Union[str, Sequence[str], None] = 'a7c41e9b2d10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('last_paper_date', sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'last_paper_date')
