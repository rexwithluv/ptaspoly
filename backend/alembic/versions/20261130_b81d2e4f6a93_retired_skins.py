"""retired skins: ria -> casina, minimal and moderno -> rua (#45)

Only the stored interface preferences change (users.ui_prefs JSON); no schema change.

Revision ID: b81d2e4f6a93
Revises: c3e8f1a90b27
Create Date: 2026-11-30 15:00:00

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b81d2e4f6a93'
down_revision: Union[str, Sequence[str], None] = 'c3e8f1a90b27'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW = {"ria": "casina", "minimal": "rua", "moderno": "rua"}


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, ui_prefs FROM users WHERE ui_prefs IS NOT NULL")).fetchall()
    for user_id, raw in rows:
        prefs = json.loads(raw) if isinstance(raw, (str, bytes)) else dict(raw or {})
        if prefs.get("theme") in NEW:
            prefs["theme"] = NEW[prefs["theme"]]
            conn.execute(sa.text("UPDATE users SET ui_prefs = :p WHERE id = :id"), {"p": json.dumps(prefs), "id": user_id})


def downgrade() -> None:
    """The old skins are gone from the code: nothing to restore."""
