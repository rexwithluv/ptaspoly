"""Runtime configuration, read from environment variables (prefix ``CASINA_``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CASINA_", env_file=".env", extra="ignore")

    app_name: str = "PtasPoly"
    # Public URL of the app (no trailing slash). Its path is the base path, e.g. /casina
    public_url: str = "http://localhost:8080/casina"
    database_url: str = "mysql+pymysql://casina:casina@localhost:3306/casina?charset=utf8mb4"
    config_dir: Path = Path(__file__).resolve().parents[3] / "config"
    default_board: str = "default"
    # CHANGELOG.md for the "what's new" page (default: next to config/, where the image puts it)
    changelog_path: Path | None = None

    # sessions & security
    session_cookie: str = "casina_session"
    session_days: int = 60

    # data retention, in days (issue #36; shown in the privacy policy)
    retention_notification_days: int = 30  # notifications already sent / failed
    retention_security_days: int = 90  # security log (logins, password changes...)
    retention_lobby_days: int = 30  # rooms that never started, with no activity
    retention_unverified_days: int = 7  # e-mail never verified and never played (only with SMTP)
    cookie_secure: bool = True
    # extra origins allowed for state-changing requests (comma separated), besides public_url
    extra_allowed_origins: str = ""
    login_rate_limit: int = 10  # attempts per 15 minutes per IP and per e-mail
    trust_proxy_headers: bool = True

    # web push (VAPID). Generate with scripts/generate_vapid_keys.py
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@example.com"

    # e-mail (SMTP)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "PtasPoly <no-reply@example.com>"
    smtp_starttls: bool = True
    smtp_ssl: bool = False

    # time zone used to format deadlines in notifications
    timezone: str = "Europe/Madrid"

    # privacy contact shown on the legal pages
    privacy_contact: str = "privacy@example.com"
    data_controller: str = "La persona que administra esta instancia"

    # worker
    worker_poll_seconds: float = Field(default=5.0, gt=0)

    # e2e only: scripted dice and game set-up endpoints under /test. Refused unless the app
    # runs on localhost (see casina_api.routers.testing); never set it in production.
    test_mode: bool = False

    # the running release, set when the image is built (v1.2.3 or sha-xxxxxxx; "dev" locally)
    version: str = "dev"

    # monitoring: "json" in production (one JSON object per log line)
    log_format: Literal["text", "json"] = "text"
    # dead man's switch (e.g. Healthchecks.io): the worker pings this URL every few minutes
    healthcheck_worker_url: str = ""

    @property
    def test_mode_allowed(self) -> bool:
        """Test endpoints only ever exist for a local public URL (the docker compose e2e stack)."""
        return urlsplit(self.public_url).hostname in {"localhost", "127.0.0.1"}

    @property
    def base_path(self) -> str:
        return urlsplit(self.public_url).path.rstrip("/")

    @property
    def api_prefix(self) -> str:
        return f"{self.base_path}/api"

    @property
    def origin(self) -> str:
        parts = urlsplit(self.public_url)
        return f"{parts.scheme}://{parts.netloc}"

    @property
    def allowed_origins(self) -> set[str]:
        extra = {o.strip().rstrip("/") for o in self.extra_allowed_origins.split(",") if o.strip()}
        return {self.origin} | extra

    @property
    def push_enabled(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key)

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host)


@lru_cache
def get_settings() -> Settings:
    return Settings()
