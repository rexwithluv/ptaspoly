"""moderation (#130): reports, and wall messages hidden by the administration

Revision ID: d8e0f2a4b6c9
Revises: c7d9e1f3a5b8
Create Date: 2026-12-22 20:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd8e0f2a4b6c9'
down_revision: Union[str, Sequence[str], None] = 'c7d9e1f3a5b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BigId = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')


def upgrade() -> None:
    with op.batch_alter_table('game_messages') as batch:
        batch.add_column(sa.Column('hidden_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('hidden_by', BigId, nullable=True))
        batch.create_foreign_key('fk_game_messages_hidden_by', 'users', ['hidden_by'], ['id'], ondelete='SET NULL')
    op.create_table(
        'reports',
        sa.Column('id', BigId, primary_key=True),
        sa.Column('reporter_id', BigId, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('target_kind', sa.String(20), nullable=False),
        sa.Column('target_id', BigId, nullable=False),
        sa.Column('target_user_id', BigId, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('game_id', BigId, sa.ForeignKey('games.id', ondelete='SET NULL'), nullable=True),
        sa.Column('reason', sa.String(20), nullable=False),
        sa.Column('details', sa.String(300), nullable=True),
        sa.Column('excerpt', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('status', sa.String(10), nullable=False),
        sa.Column('resolved_by', BigId, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.Column('action', sa.String(20), nullable=True),
    )
    op.create_index('ix_reports_reporter_id', 'reports', ['reporter_id'])
    op.create_index('ix_reports_target_user_id', 'reports', ['target_user_id'])
    op.create_index('ix_reports_status_created', 'reports', ['status', 'created_at'])


def downgrade() -> None:
    op.drop_table('reports')  # its indexes go with it
    with op.batch_alter_table('game_messages') as batch:
        batch.drop_constraint('fk_game_messages_hidden_by', type_='foreignkey')
        batch.drop_column('hidden_by')
        batch.drop_column('hidden_at')
