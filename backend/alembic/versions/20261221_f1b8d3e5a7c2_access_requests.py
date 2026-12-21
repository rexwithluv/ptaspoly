"""waiting list (#27): access_requests

Revision ID: f1b8d3e5a7c2
Revises: e7a3c2b18f45
Create Date: 2026-12-21 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f1b8d3e5a7c2'
down_revision: Union[str, Sequence[str], None] = 'e7a3c2b18f45'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')


def upgrade() -> None:
    op.create_table(
        'access_requests',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('email', sa.String(length=254), nullable=False, unique=True),
        sa.Column('display_name', sa.String(length=40), nullable=False),
        sa.Column('locale', sa.String(length=5), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=True, unique=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('confirmed_at', sa.DateTime(), nullable=True),
        sa.Column('decided_at', sa.DateTime(), nullable=True),
        sa.Column('decided_by', BigId, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('invitation_id', BigId, sa.ForeignKey('invitations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('mail', sa.String(length=12), nullable=True),
        sa.Column('mail_link', sa.String(length=400), nullable=True),
        sa.Column('mail_attempts', sa.Integer(), nullable=False),
        sa.Column('mail_next_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_access_requests_status', 'access_requests', ['status'])


def downgrade() -> None:
    op.drop_index('ix_access_requests_status', table_name='access_requests')
    op.drop_table('access_requests')
