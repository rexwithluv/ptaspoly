"""Runtime configuration, read from environment variables (prefix ``PTASPOLY_``).

Until v2.0 the prefix was ``CASINA_``: those names still work (they are
copied to the new ones when these are not set) and the app logs which ones to rename.
"""

from __future__ import annotations

import logging
import os
from collections.abc import MutableMapping
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PREFIX = "PTASPOLY_"
OLD_PREFIX = "CASINA" + "_"  # the name before v2.0 (split so the leftover check does not flag it)


def adopt_old_names(environ: MutableMapping[str, str] | None = None) -> list[str]:
    """Copy each old-prefix variable to its PTASPOLY_ name when that one is not set. Returns the
    old names found, so they can be reported (they may go in a later major version)."""
    env = os.environ if environ is None else environ
    found = []
    for key, value in list(env.items()):
        if key.startswith(OLD_PREFIX):
            found.append(key)
            env.setdefault(PREFIX + key[len(OLD_PREFIX):], value)
    return sorted(found)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=PREFIX, env_file=".env", extra="ignore")

    app_name: str = "PtasPoly"
    # Public URL of the app (no trailing slash). Its path, if any, is the base path
    public_url: str = "http://localhost:8080"
    database_url: str = "mysql+pymysql://ptaspoly:ptaspoly@localhost:3306/ptaspoly?charset=utf8mb4"
    config_dir: Path = Path(__file__).resolve().parents[3] / "config"
    default_board: str = "default"
    # CHANGELOG.md for the "what's new" page (default: next to config/, where the image puts it)
    changelog_path: Path | None = None

    # sessions & security
    session_cookie: str = "ptaspoly_session"
    session_days: int = 60

    # data retention, in days (issue #36; shown in the privacy policy)
    retention_notification_days: int = 30  # notifications already sent / failed
    retention_security_days: int = 90  # security log (logins, password changes...)
    retention_lobby_days: int = 30  # rooms that never started, with no activity
    retention_unverified_days: int = 7  # e-mail never verified and never played (only with SMTP)
    retention_access_unconfirmed_days: int = 7  # waiting list requests whose e-mail was never confirmed
    retention_access_decided_days: int = 90  # waiting list requests already let in or declined
    retention_report_days: int = 365  # reports (#130) already resolved or dismissed
    retention_feedback_days: int = 365  # the mailbox: messages already answered or archived
    retention_chat_image_days: int = 30  # chat pictures (#253), counted from the end of their game
    # pictures in the chat (#253), all of them together, in MB: they live in the database and in every
    # backup copy (19 of them with the default CronJob and init container). 0 turns pictures off.
    chat_images_max_mb: int = 60
    cookie_secure: bool = True
    # extra origins allowed for state-changing requests (comma separated), besides public_url
    extra_allowed_origins: str = ""
    # new accounts in 24 hours before signing up without an invitation stops until the next day
    open_registrations_per_day: int = 200
    login_rate_limit: int = 10  # attempts per 15 minutes per IP and per e-mail
    # two-step verification (#129): a Fernet key that encrypts TOTP secrets; empty = not available
    totp_key: str = ""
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
    # where replies go (Reply-To of every e-mail); empty: the sender
    smtp_reply_to: str = ""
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
    # runs on localhost (see ptaspoly_api.routers.testing); never set it in production.
    test_mode: bool = False

    # the running release, set when the image is built (v1.2.3 or sha-xxxxxxx; "dev" locally)
    version: str = "dev"

    # the mailbox in a PRIVATE GitHub repository («owner/name»): one unsigned issue per message. Empty: it stays here.
    # The key (only the worker needs it) can be limited to that repository. See docs/DEPLOY.md
    mailbox_repo: str = Field(default="", pattern=r"^([\w.-]+/[\w.-]+)?$")
    mailbox_token: str = ""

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
    old = adopt_old_names()
    if old:
        logging.getLogger("ptaspoly.settings").warning(
            "old variable names still in use (rename them to %s…; they may stop working in a later major version): %s",
            PREFIX, ", ".join(old))
    return Settings()
