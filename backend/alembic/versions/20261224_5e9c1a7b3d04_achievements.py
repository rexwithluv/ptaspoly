"""achievements: what each player has done in each game, the achievements reached and the prizes worn

Revision ID: 5e9c1a7b3d04
Revises: 681706e91f56
Create Date: 2026-12-24 21:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = '5e9c1a7b3d04'
down_revision: Union[str, Sequence[str], None] = '681706e91f56'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    big = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
    op.create_table(
        "game_feats",
        sa.Column("game_id", big, sa.ForeignKey("games.id", ondelete="CASCADE"), primary_key=True, autoincrement=False),
        sa.Column("rev", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.create_table(
        "achievements",
        sa.Column("id", big, primary_key=True),
        sa.Column("user_id", big, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key", sa.String(30), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("reached_at", sa.DateTime(), nullable=False),
        sa.Column("happened_at", sa.DateTime(), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=True),
        sa.Column("quiet", sa.Boolean(), nullable=False),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("user_id", "key", "level"),
    )
    op.create_index("ix_achievements_reached_at", "achievements", ["reached_at"])
    with op.batch_alter_table("news_reactions") as batch:
        batch.alter_column("event_id", existing_type=big, nullable=True)
        batch.add_column(sa.Column("achievement_id", big, nullable=True))
        batch.create_foreign_key("fk_news_reactions_achievement", "achievements", ["achievement_id"], ["id"], ondelete="CASCADE")
        batch.create_unique_constraint("uq_news_reactions_achievement", ["achievement_id", "user_id"])
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("frame", sa.String(20), nullable=True))
        batch.add_column(sa.Column("title", sa.String(20), nullable=True))
        batch.add_column(sa.Column("showcase", sa.JSON(), nullable=True))
        # 0: the accounts of before have their games still to be read; new ones start up to date
        batch.add_column(sa.Column("feats_rev", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        for column in ("feats_rev", "showcase", "title", "frame"):
            batch.drop_column(column)
    op.execute("DELETE FROM news_reactions WHERE event_id IS NULL")
    with op.batch_alter_table("news_reactions") as batch:
        batch.drop_constraint("fk_news_reactions_achievement", type_="foreignkey")
        batch.drop_constraint("uq_news_reactions_achievement", type_="unique")
        batch.drop_column("achievement_id")
        batch.alter_column("event_id", existing_type=sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False)
    op.drop_table("achievements")
    op.drop_table("game_feats")
