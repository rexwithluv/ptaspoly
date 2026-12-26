"""API tests. SQLite by default; set TEST_DATABASE_URL to run against MariaDB (as CI does)."""

import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp())


def _database_url() -> str:
    """SQLite in a folder of its own, or TEST_DATABASE_URL. With pytest -n, each worker gets its own
    MariaDB database (ptaspoly_test_gw0, _gw1...), created here, so the API tests run side by side."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        return f"sqlite:///{_tmp}/test.db"
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if not worker:
        return url
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    u = make_url(url)
    mine = u.set(database=f"{u.database}_{worker}")
    server = create_engine(u.set(database=None))
    with server.begin() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{mine.database}` CHARACTER SET utf8mb4"))
    server.dispose()
    return mine.render_as_string(hide_password=False)


os.environ["PTASPOLY_DATABASE_URL"] = _database_url()
os.environ["PTASPOLY_COOKIE_SECURE"] = "false"
os.environ["PTASPOLY_PUBLIC_URL"] = "http://testserver"
os.environ["PTASPOLY_VAPID_PUBLIC_KEY"] = ""
os.environ["PTASPOLY_VAPID_PRIVATE_KEY"] = ""
os.environ["PTASPOLY_SMTP_HOST"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from ptaspoly_api.db import Base, get_engine, get_sessionmaker  # noqa: E402
from ptaspoly_api.deps import get_dice  # noqa: E402
from ptaspoly_api.main import create_app  # noqa: E402
from ptaspoly_api.notifications.base import Delivery, DeliveryResult  # noqa: E402
from ptaspoly_api.routers import background  # noqa: E402

API = "/api"
HEADERS = {"X-Requested-With": "ptaspoly"}
PASSWORD = "una-contraseña-larga"


class ScriptedDice:
    """Rolls the queued values, then (1, 2) forever. Shuffle keeps order."""

    def __init__(self):
        self.queue = []

    def roll(self):
        return self.queue.pop(0) if self.queue else (1, 2)

    def shuffle(self, items):
        return list(items)


class FakeNotifier:
    def __init__(self, channel, result=Delivery.OK):
        self.channel = channel
        self.result = result
        self.sent = []

    def send(self, recipient, message):
        self.sent.append((recipient, message))
        return DeliveryResult(self.result)


_tables_made = False


def _empty(engine):
    """Every table empty, without making them again: in MariaDB creating forty tables takes about a second, and each
    test starts with none. Only the tables the last test wrote to are touched."""
    with engine.connect() as conn:
        tables = [t.name for t in Base.metadata.tables.values()]
        # our own table names, nothing from outside
        rows = " UNION ALL ".join(f"SELECT '{n}' WHERE EXISTS (SELECT 1 FROM `{n}`)" for n in tables)  # noqa: S608
        used = conn.execute(text(rows)).scalars().all()
        if not used:
            return
        mysql = engine.dialect.name in ("mysql", "mariadb")
        if mysql:
            conn.execute(text("SET SESSION foreign_key_checks = 0"))
        for name in used:
            conn.execute(text(f"DELETE FROM `{name}`"))  # noqa: S608
        if mysql:
            conn.execute(text("SET SESSION foreign_key_checks = 1"))
        conn.commit()


@pytest.fixture
def db_reset():
    global _tables_made
    engine = get_engine()
    if _tables_made:
        _empty(engine)
    else:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        _tables_made = True
    yield
    engine.dispose()


@pytest.fixture
def dice():
    return ScriptedDice()


@pytest.fixture
def app(db_reset, dice):
    application = create_app()
    application.dependency_overrides[get_dice] = lambda: dice
    background._dispatcher = None
    background.ENABLED = False
    return application


@pytest.fixture
def db():
    with get_sessionmaker()() as session:
        yield session


def make_client(app):
    return TestClient(app, base_url="http://testserver", headers=HEADERS)


@pytest.fixture
def client(app):
    return make_client(app)


def create_invite(admin=False, uses=1, game_id=None):
    from datetime import timedelta

    from ptaspoly_api.db import utcnow
    from ptaspoly_api.models import Invitation
    from ptaspoly_api.security import new_code

    with get_sessionmaker()() as s:
        inv = Invitation(code=new_code(), max_uses=uses, grants_admin=admin, game_id=game_id,
                         expires_at=utcnow() + timedelta(days=1))
        s.add(inv)
        s.commit()
        return inv.code


@pytest.fixture
def register(app):
    def _register(name="Lyn", email=None, admin=False):
        c = make_client(app)
        code = create_invite(admin=admin)
        r = c.post(f"{API}/auth/register", json={
            "code": code, "email": email or f"{name.lower()}@example.com", "password": PASSWORD,
            "display_name": name, "locale": "es", "accept_legal": True, "adult": True,
        })
        assert r.status_code == 201, r.text
        return c

    return _register
