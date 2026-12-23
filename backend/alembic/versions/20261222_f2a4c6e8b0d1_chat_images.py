"""chat images (#253): game_message_images, the picture of a wall message (expires with its game)

Revision ID: f2a4c6e8b0d1
Revises: f0a2b4c6d8e1
Create Date: 2026-12-22 22:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


revision: str = 'f2a4c6e8b0d1'
down_revision: Union[str, Sequence[str], None] = 'f0a2b4c6d8e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')
# MEDIUMBLOB on MariaDB (up to 16 MB; a plain BLOB stops at 64 KB)
ImageBytes = sa.LargeBinary().with_variant(mysql.MEDIUMBLOB(), 'mysql', 'mariadb')


def upgrade() -> None:
    op.create_table(
        'game_message_images',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('message_id', BigId, sa.ForeignKey('game_messages.id', ondelete='CASCADE'), nullable=False),
        sa.Column('game_id', BigId, sa.ForeignKey('games.id', ondelete='CASCADE'), nullable=False),
        sa.Column('content_type', sa.String(20), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('data', ImageBytes, nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expired_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('message_id'),
    )
    op.create_index(op.f('ix_game_message_images_game_id'), 'game_message_images', ['game_id'], unique=False)


def downgrade() -> None:
    op.drop_table('game_message_images')  # its indexes go with it
