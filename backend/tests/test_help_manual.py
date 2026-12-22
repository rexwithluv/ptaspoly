"""The game manual (config/help/*/rules.md) stays parallel in es and gl, and its images exist."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HELP = ROOT / "config" / "help"
STATIC = ROOT / "frontend" / "static"
IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
HEADING = re.compile(r"^#{1,3} ", re.M)


def _manual(locale: str) -> str:
    return (HELP / locale / "rules.md").read_text("utf-8")


def test_es_and_gl_have_the_same_shape():
    es, gl = _manual("es"), _manual("gl")
    assert len(HEADING.findall(es)) == len(HEADING.findall(gl))
    assert len(IMG.findall(es)) == len(IMG.findall(gl))


def test_images_exist_have_alt_text_and_match_the_language():
    for locale in ("es", "gl"):
        images = IMG.findall(_manual(locale))
        assert images, locale
        for alt, src in images:
            assert len(alt) > 20, src  # a real description, not just a word
            assert src.startswith("/help-img/") and src.endswith(f"-{locale}.svg"), src
            assert (STATIC / src.lstrip("/")).is_file(), src
