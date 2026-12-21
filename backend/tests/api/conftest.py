"""API tests. SQLite by default; set TEST_DATABASE_URL to run against MariaDB (as CI does)."""

import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp())
os.environ["PTASPOLY_DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ["PTASPOLY_COOKIE_SECURE"] = "false"
os.environ["PTASPOLY_PUBLIC_URL"] = "http://testserver"
os.environ["PTASPOLY_VAPID_PUBLIC_KEY"] = ""
os.environ["PTASPOLY_VAPID_PRIVATE_KEY"] = ""
os.environ["PTASPOLY_SMTP_HOST"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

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


@pytest.fixture
def db_reset():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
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
