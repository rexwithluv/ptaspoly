"""the newest version each player has been told about with a notice (#339)

Revision ID: c4e7a1d2b9f6
Revises: 5e9c1a7b3d04
Create Date: 2026-12-25 02:30:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'c4e7a1d2b9f6'
down_revision: Union[str, Sequence[str], None] = '5e9c1a7b3d04'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("notified_version", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "notified_version")
