"""soundtrack: the tracks the administration uploads for each board

Revision ID: a7c3e9b1d504
Revises: e6f1a4c8d293
Create Date: 2026-12-27 12:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision: str = 'a7c3e9b1d504'
down_revision: Union[str, Sequence[str], None] = 'e6f1a4c8d293'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')
Bytes = sa.LargeBinary().with_variant(mysql.MEDIUMBLOB(), 'mysql', 'mariadb')


def upgrade() -> None:
    op.create_table(
        'soundtrack_tracks',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('board_id', sa.String(40), nullable=False),
        sa.Column('title', sa.String(80), nullable=False),
        sa.Column('content_type', sa.String(20), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('seconds', sa.Integer(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index(op.f('ix_soundtrack_tracks_board_id'), 'soundtrack_tracks', ['board_id'], unique=False)
    op.create_table(
        'soundtrack_chunks',
        sa.Column('track_id', BigId, sa.ForeignKey('soundtrack_tracks.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('seq', sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column('data', Bytes, nullable=False),
    )


def downgrade() -> None:
    op.drop_table('soundtrack_chunks')
    op.drop_table('soundtrack_tracks')
