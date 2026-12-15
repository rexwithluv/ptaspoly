"""admin games (#116): games.archived_at and security_events.detail

Revision ID: d4f2a7c91e30
Revises: b81d2e4f6a93
Create Date: 2026-12-02 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4f2a7c91e30'
down_revision: Union[str, Sequence[str], None] = 'b81d2e4f6a93'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # archived by the administration: out of everyone's lists (it can be unarchived)
    op.add_column('games', sa.Column('archived_at', sa.DateTime(), nullable=True))
    # what an administration action was about, e.g. "game:Ab12Cd34"
    op.add_column('security_events', sa.Column('detail', sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column('security_events', 'detail')
    op.drop_column('games', 'archived_at')
