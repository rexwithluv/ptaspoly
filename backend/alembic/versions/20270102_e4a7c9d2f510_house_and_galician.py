"""«De la casa», and since when somebody has the game in Galician

Revision ID: e4a7c9d2f510
Revises: d1f6b2c4e837
Create Date: 2027-01-02 12:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'e4a7c9d2f510'
down_revision: Union[str, Sequence[str], None] = 'd1f6b2c4e837'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('gl_since', sa.DateTime(), nullable=True))
    op.add_column('users', sa.Column('house', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('users', sa.Column('house_hidden', sa.Boolean(), nullable=False, server_default=sa.false()))
    # nobody wrote down when they changed it: who has it in Galician today counts from the beginning
    op.execute("UPDATE users SET gl_since = created_at WHERE locale = 'gl'")


def downgrade() -> None:
    op.drop_column('users', 'house_hidden')
    op.drop_column('users', 'house')
    op.drop_column('users', 'gl_since')
