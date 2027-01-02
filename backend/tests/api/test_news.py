"""What's new (issue #62): the changelog in the app and a notice of versions not seen yet."""

from pathlib import Path

import pytest
from sqlalchemy import select, update

from ptaspoly_api.models import Notification, User
from ptaspoly_api.notifications.dispatcher import Dispatcher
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


def _notices(db):
    db.rollback()
    return [(n.payload["version"], n.status) for n in db.scalars(select(Notification).where(Notification.kind == "new_version").order_by(Notification.id))]


def _announce(db):
    db.rollback()
    while changelog.announce(db, limit=1):  # in steps, as the worker does
        pass


def test_a_notice_once_per_version_with_new_functions(register, release, db):
    release("v1.1.0")
    register("Ana")
    _announce(db)
    assert _notices(db) == []  # a new account knows the version it came with
    release("v1.2.0")
    _announce(db)
    _announce(db)
    assert _notices(db) == [("v1.2.0", "pending")]
    release("v1.3.0")  # another one before the first left: only the newest goes
    _announce(db)
    assert _notices(db) == [("v1.2.0", "skipped"), ("v1.3.0", "pending")]
    db.query(Notification).delete()  # the outbox is purged after some days: still told
    db.commit()
    _announce(db)
    assert _notices(db) == []
    note = Notification(user_id=1, kind="new_version", payload={"version": "v1.3.0"}, dedup_key="x")
    message = Dispatcher(notifiers={}).build_message(note, db.scalar(select(User)))
    assert message.url.endswith("/news") and "v1.3.0" in message.body


def test_no_notice_for_whoever_read_the_news_or_for_small_fixes(register, release, db, tmp_path):
    release("v1.1.0")
    register("Ana")
    c = register("Bea")
    release("v1.2.0")
    c.post(f"{API}/me/news-seen")
    _announce(db)
    assert _notices(db) == [("v1.2.0", "pending")]  # only Ana's
    fix = CHANGELOG.replace("## [v1.2.0]", "## [v1.2.1] — 2026-11-30\n\n- Un arreglo.\n\n## [v1.2.0]")
    (tmp_path / "CHANGELOG.md").write_text(fix, encoding="utf-8")
    release("v1.2.1")
    assert changelog.to_announce() == "v1.2.0"
    _announce(db)
    assert _notices(db) == [("v1.2.0", "pending")]
    # Ana reads them while the notice waits: it does not go
    db.execute(update(User).values(last_seen_version="v1.2.1", quiet_start=None, quiet_end=None))
    db.commit()
    Dispatcher(notifiers={}).process_pending(db)
    assert _notices(db) == [("v1.2.0", "skipped")]


@pytest.mark.parametrize("version", ["dev", "sha-1234abc"])
def test_no_notice_from_a_test_build(register, release, db, version):
    release("v1.1.0")
    register("Ana")
    release(version)
    _announce(db)
    assert _notices(db) == []


def test_nothing_is_written_above_the_versions():
    """A line above the first version belongs to none: nobody would ever read it in the app."""
    path = Path(__file__).resolve().parents[3] / "CHANGELOG.md"
    intro = path.read_text(encoding="utf-8").split("\n## [")[0]
    assert [x.split(" ")[1] for x in intro.splitlines() if x.startswith("- ")] == ["**PARCHE**", "**MENOR**", "**MAYOR**"]


def test_every_version_goes_by_new_improved_and_fixed():
    """What players read is always under «Nuevo», «Mejorado» and «Arreglado», in that order and without
    the empty ones. Only the two premieres, v3.0.0 and v1.0.0, go by theme."""
    path = Path(__file__).resolve().parents[3] / "CHANGELOG.md"
    kinds = ["Nuevo", "Mejorado", "Arreglado"]
    wrong = {}
    for part in path.read_text(encoding="utf-8").split("\n## [")[1:]:
        version, body = part.split("]", 1)
        if version in ("v3.0.0", "v1.0.0"):
            continue
        players = body.split("\n### Para quien administra")[0]
        before, *sections = players.split("\n### ")
        titles = [s.split("\n")[0] for s in sections]
        if (
            titles != [k for k in kinds if k in titles]  # another name, twice or out of order
            or any("\n- " not in s for s in sections)  # empty
            or ("\n- " in before and "**Al desplegar" not in before)  # a line under no heading
            or (version != "Sin publicar" and not titles)
        ):
            wrong[version] = titles
    assert not wrong, f"versions whose headings are not {kinds}, in that order: {wrong}"
