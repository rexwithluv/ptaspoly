from __future__ import annotations

from typing import Literal

from fastapi import APIRouter

from ..services.accounts import legal_versions
from ..services.games import error
from ..settings import get_settings

router = APIRouter(prefix="/legal", tags=["legal"])


@router.get("/{document}")
def get_document(document: Literal["terms", "privacy", "cookies"], locale: Literal["es", "gl"] = "es"):
    s = get_settings()
    path = s.config_dir / "legal" / locale / f"{document}.md"
    if not path.is_file():
        raise error("not_found", 404)
    text = path.read_text("utf-8")
    for key, value in {
        "{app}": s.app_name,
        "{controller}": s.data_controller,
        "{contact}": s.privacy_contact,
        "{url}": s.public_url,
    }.items():
        text = text.replace(key, value)
    return {"document": document, "version": legal_versions().get(document, 1), "markdown": text}
