"""The game manual (config/help/*/rules.md) stays parallel in es and gl, drawings included."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HELP = ROOT / "config" / "help"
FIGURES = ROOT / "frontend" / "src" / "lib" / "components" / "help" / "figures.ts"
IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
HEADING = re.compile(r"^#{1,3} ", re.M)


def _manual(locale: str) -> str:
    return (HELP / locale / "rules.md").read_text("utf-8")


def test_es_and_gl_have_the_same_shape():
    es, gl = _manual("es"), _manual("gl")
    assert len(HEADING.findall(es)) == len(HEADING.findall(gl))
    # the same drawings in the same order
    assert [src for _, src in IMG.findall(es)] == [src for _, src in IMG.findall(gl)]


def test_drawings_exist_and_have_alt_text():
    known = FIGURES.read_text("utf-8")
    for locale in ("es", "gl"):
        images = IMG.findall(_manual(locale))
        assert images, locale
        for alt, src in images:
            assert len(alt) > 20, src  # a real description, not just a word
            assert re.fullmatch(r"fig:[a-z]+", src), src
            assert re.search(rf"^  {src[4:]}: ", known, re.M), src
