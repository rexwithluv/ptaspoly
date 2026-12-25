"""open registration: until when an address can stay unconfirmed, and the server's own switches

Revision ID: d5b9e3a7c182
Revises: a8d3f0c61e57
Create Date: 2026-12-25 18:00:00

"""
from datetime import datetime, timedelta, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'd5b9e3a7c182'
down_revision: Union[str, Sequence[str], None] = 'a8d3f0c61e57'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("verify_by", sa.DateTime(), nullable=True))
    # the accounts of before get a week from this update: nobody is left out from one day to the next
    users = sa.table("users", sa.column("email_verified_at", sa.DateTime()), sa.column("verify_by", sa.DateTime()))
    week = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) + timedelta(days=7)
    op.execute(users.update().where(users.c.email_verified_at.is_(None)).values(verify_by=week))
    op.create_table(
        "server_settings",
        sa.Column("name", sa.String(40), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("server_settings")
    op.drop_column("users", "verify_by")
