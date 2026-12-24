"""news_reactions: a reaction for each person to a piece of news of "O Xornal"

Revision ID: c7d9e1f3a5b8
Revises: b6c8d0e2f4a7
Create Date: 2026-12-24 15:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'c7d9e1f3a5b8'
down_revision: Union[str, Sequence[str], None] = 'b6c8d0e2f4a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    big = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
    op.create_table(
        "news_reactions",
        sa.Column("id", big, primary_key=True),
        sa.Column("event_id", big, sa.ForeignKey("game_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", big, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("event_id", "user_id"),
    )
    op.create_index("ix_news_reactions_user_id", "news_reactions", ["user_id"])


def downgrade() -> None:
    op.drop_table("news_reactions")
