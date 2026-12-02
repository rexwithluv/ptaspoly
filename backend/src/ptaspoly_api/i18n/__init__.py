"""Tiny translation catalogue for server-generated texts (push and e-mail)."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources

DEFAULT_LOCALE = "es"


@lru_cache
def _catalog(locale: str) -> dict[str, str]:
    path = resources.files("ptaspoly_api").joinpath(f"i18n/{locale}.json")
    return json.loads(path.read_text("utf-8"))


def t(locale: str | None, key: str, **params: object) -> str:
    loc = locale if locale in ("es", "gl") else DEFAULT_LOCALE
    text = _catalog(loc).get(key) or _catalog(DEFAULT_LOCALE).get(key) or key
    return text.format(**params) if params else text
