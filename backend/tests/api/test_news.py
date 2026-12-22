"""What's new (issue #62): the changelog in the app and a notice of versions not seen yet."""

import pytest
from sqlalchemy import update

from ptaspoly_api.models import User
from ptaspoly_api.services import changelog
from ptaspoly_api.settings import get_settings

from .conftest import API

CHANGELOG = """# Cambios

## [Sin publicar]

- Algo que aún no salió.

## [v1.3.0] — 2026-12-01

**Al desplegar:** cambia algo en tu servidor.

```bash
kubectl hazlo
```

### Añadido

- Avisos de turno en otras partidas.

### Para quien administra

- Nuevo ajuste PTASPOLY_COSA.

## [v1.2.0] — 2026-11-29

### Cambiado

- Textos revisados.

## [v1.1.0] — 2026-11-28

- Dados planos.

[v1.1.0]: https://example.com/releases/v1.1.0
"""


@pytest.fixture
def release(monkeypatch, tmp_path):
    """Run as version `v` with the changelog above."""
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")

    def running(v):
        monkeypatch.setenv("PTASPOLY_VERSION", v)
        monkeypatch.setenv("PTASPOLY_CHANGELOG_PATH", str(tmp_path / "CHANGELOG.md"))
        get_settings.cache_clear()

    yield running
    get_settings.cache_clear()


def test_changelog_lists_released_versions_for_players(client, release):
    release("v1.3.0")
    versions = client.get(f"{API}/help/changelog").json()["versions"]
    assert [v["version"] for v in versions] == ["v1.3.0", "v1.2.0", "v1.1.0"]
    assert versions[0]["date"] == "2026-12-01"
    text = versions[0]["markdown"]
    assert "Avisos de turno" in text
    assert "Al desplegar" not in text and "kubectl" not in text  # notes for the server admin
    assert "PTASPOLY_COSA" not in text and "administra" not in text
    assert "example.com" not in versions[2]["markdown"]  # link definitions


def test_new_accounts_have_nothing_new(register, release):
    release("v1.3.0")
    c = register("Nueva")
    assert c.get(f"{API}/me").json()["news"] == []


def test_versions_not_seen_yet_and_marking_them_seen(register, release, db):
    release("v1.1.0")
    c = register("Ana")
    release("v1.3.0")  # two versions later
    assert c.get(f"{API}/me").json()["news"] == ["v1.3.0", "v1.2.0"]
    assert c.post(f"{API}/me/news-seen").json()["news"] == []
    assert c.get(f"{API}/me").json()["news"] == []


def test_accounts_from_before_only_hear_about_the_running_version(register, release, db):
    release("v1.3.0")
    c = register("Antigua")
    db.execute(update(User).values(last_seen_version=None))
    db.commit()
    assert c.get(f"{API}/me").json()["news"] == ["v1.3.0"]


@pytest.mark.parametrize("version", ["dev", "sha-1234abc"])
def test_no_notice_on_builds_that_are_not_releases(register, release, db, version):
    release(version)
    c = register("Dev")
    db.execute(update(User).values(last_seen_version="v1.0.0"))
    db.commit()
    assert c.get(f"{API}/me").json()["news"] == []
    c.post(f"{API}/me/news-seen")
    db.rollback()
    assert db.query(User).one().last_seen_version == "v1.0.0"  # unchanged


def test_the_real_changelog_parses():
    """CHANGELOG.md itself: every version section is found, newest first, without admin notes."""
    changelog._read.cache_clear()
    versions = changelog.released_versions()
    assert versions and versions[0]["version"].startswith("v")
    numbers = [changelog.parse_version(v["version"]) for v in versions]
    assert numbers == sorted(numbers, reverse=True)
    assert all("Al desplegar" not in v["markdown"] and "Para quien administra" not in v["markdown"] for v in versions)


def test_every_version_tells_players_something():
    """«Novedades» shows each version without its admin notes: one with nothing else would be an
    empty page (it happened with v2.19.2). Even a server-only fix gets a line for players."""
    changelog._read.cache_clear()
    empty = [v["version"] for v in changelog.released_versions() if not v["markdown"].strip()]
    assert not empty, f"versions with nothing for players in CHANGELOG.md: {empty}"
