from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter

from ..services.accounts import legal_versions
from ..services.changelog import released_versions
from ..services.games import error
from ..settings import get_settings

router = APIRouter(prefix="/legal", tags=["legal"])
# {if:github}…{/if} only when the mailbox has a repository connected, {if:no-github}…{/if} only when it has not
CONDITION = re.compile(r"\{if:(no-)?github\}(.*?)\{/if\}", re.DOTALL)


def _render(path, s) -> str:
    text = CONDITION.sub(lambda m: m[2] if bool(m[1]) != bool(s.mailbox_repo) else "", path.read_text("utf-8"))
    for key, value in {
        "{app}": s.app_name,
        "{controller}": s.data_controller,
        "{contact}": s.privacy_contact,
        "{url}": s.public_url,
        "{session_days}": str(s.session_days),
        "{security_days}": str(s.retention_security_days),
        "{notification_days}": str(s.retention_notification_days),
        "{lobby_days}": str(s.retention_lobby_days),
        "{unverified_days}": str(s.retention_unverified_days),
        "{access_unconfirmed_days}": str(s.retention_access_unconfirmed_days),
        "{access_decided_days}": str(s.retention_access_decided_days),
        "{chat_image_days}": str(s.retention_chat_image_days),
        "{report_days}": str(s.retention_report_days),
        "{feedback_days}": str(s.retention_feedback_days),
    }.items():
        text = text.replace(key, value)
    return text


help_router = APIRouter(prefix="/help", tags=["help"])


@help_router.get("/changelog")
def get_changelog():
    """Released versions, newest first, as players read them (issue #62)."""
    return {"running": get_settings().version, "versions": released_versions()}


@help_router.get("/rules")
def get_rules(locale: Literal["es", "gl"] = "es"):
    s = get_settings()
    path = s.config_dir / "help" / locale / "rules.md"
    if not path.is_file():
        raise error("not_found", 404)
    return {"markdown": _render(path, s)}


@router.get("/{document}")
def get_document(document: Literal["terms", "privacy", "cookies"], locale: Literal["es", "gl"] = "es"):
    s = get_settings()
    path = s.config_dir / "legal" / locale / f"{document}.md"
    if not path.is_file():
        raise error("not_found", 404)
    text = _render(path, s)
    return {"document": document, "version": legal_versions().get(document, 1), "markdown": text}
