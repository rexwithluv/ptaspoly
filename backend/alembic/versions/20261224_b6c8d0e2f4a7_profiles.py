"""profiles: a phrase, a cover and what you hide from your friends

Revision ID: b6c8d0e2f4a7
Revises: a4b6c8d0e2f5
Create Date: 2026-12-24 13:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'b6c8d0e2f4a7'
down_revision: Union[str, Sequence[str], None] = 'a4b6c8d0e2f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("motto", sa.String(80), nullable=True))
    op.add_column("users", sa.Column("cover", sa.String(20), nullable=False, server_default="vila"))
    op.add_column("users", sa.Column("profile_hidden", sa.JSON(), nullable=True))


def downgrade() -> None:
    for column in ("profile_hidden", "cover", "motto"):
        op.drop_column("users", column)
