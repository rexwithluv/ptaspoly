"""the mailbox and its private issues on GitHub

Revision ID: f7a2b5d9e314
Revises: e6f1a4c8d293
Create Date: 2026-12-26 03:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'f7a2b5d9e314'
down_revision: Union[str, Sequence[str], None] = 'e6f1a4c8d293'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def _new() -> list[sa.Column]:
    return [
        # what was written before the notice about GitHub never goes there
        sa.Column("shared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("issue_number", sa.Integer(), nullable=True),
        sa.Column("issue_tried_at", sa.DateTime(), nullable=True),
        sa.Column("issue_tries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("issue_status", sa.String(10), nullable=False, server_default="open"),
        sa.Column("progress", sa.String(10), nullable=False, server_default="received"),
        sa.Column("done_in", sa.String(40), nullable=True),
        sa.Column("done_told_at", sa.DateTime(), nullable=True),
        sa.Column("draft", sa.String(1000), nullable=True),
    ]


def upgrade() -> None:
    with op.batch_alter_table("feedback") as t:
        for column in _new():
            t.add_column(column)
    op.create_table(
        "feedback_issue_gone",
        sa.Column("id", BigId, primary_key=True),
        sa.Column("feedback_id", BigId, nullable=False),
        sa.Column("issue_number", sa.Integer(), nullable=True),
        sa.Column("written_at", sa.DateTime(), nullable=False),
        sa.Column("next_try_at", sa.DateTime(), nullable=False),
        sa.Column("tries", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "feedback_sync",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("read_until", sa.DateTime(), nullable=True),
        sa.Column("problem", sa.String(20), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("feedback_sync")
    op.drop_table("feedback_issue_gone")
    with op.batch_alter_table("feedback") as t:
        for column in reversed(_new()):
            t.drop_column(column.name)
