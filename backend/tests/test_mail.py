"""The design of the e-mails (v3): one for all of them, that says what its button does."""

import re
import sys
from pathlib import Path

import pytest

from ptaspoly_api.notifications.base import Recipient
from ptaspoly_api.notifications.email import EmailNotifier
from ptaspoly_api.settings import Settings

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from preview_mails import every_mail  # noqa: E402

SETTINGS = Settings(public_url="https://ptaspoly.example", app_name="PtasPoly", _env_file=None)
MAILS = dict(every_mail(SETTINGS))


@pytest.mark.parametrize("name", MAILS)
def test_every_mail_is_whole(name):
    message = MAILS[name]
    msg = EmailNotifier("smtp.example", 587, "PtasPoly <a@ptaspoly.example>").build(
        Recipient(1, "Uxía", "es", email="uxia@example.com"), message)
    text = msg.get_body(("plain",)).get_content()
    html = msg.get_body(("html",)).get_content()
    assert not re.search(r"\{\w+\}|\bemail\.|\.(button|title|body|note)\b", text), text
    # the address goes once in the text, and in the HTML in the button and written at the end
    assert text.count(message.url) == 1 and html.count(f'href="{message.url}"') == 2
    assert f">{message.mail.button}</a>" in html
    assert "border-radius:999px" not in html and 'src="https://ptaspoly.example/icons/' in html
    assert message.mail.button not in ("Abrir PtasPoly", "Abrir")


def test_names_are_written_as_text():
    from ptaspoly_api.notifications.mail import as_html, compose

    mail = compose(SETTINGS, "es", "<b>Ana</b>", "Hola", 'Partida «<img src=x>»', "Ir", 'https://x.example/?a="b"&c')
    html = as_html(mail)
    assert "<b>Ana" not in html and "<img src=x>" not in html and 'a="b"' not in html
