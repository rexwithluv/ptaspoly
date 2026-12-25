"""Write every e-mail the app sends as HTML and text, in both languages, to look at them in a browser:

    .venv/bin/python scripts/preview_mails.py OUT_FOLDER [PUBLIC_URL]
"""

import sys
from pathlib import Path

from ptaspoly_api.models import AccessRequest, Notification, User
from ptaspoly_api.notifications.dispatcher import ACCOUNT_KINDS, ADMIN_KINDS, GAME_KINDS, Dispatcher
from ptaspoly_api.notifications.mail import as_html, as_text
from ptaspoly_api.services.access import build_message
from ptaspoly_api.settings import Settings


def every_mail(settings: Settings):
    """(name, message) of each one, with made-up people and games."""
    dispatcher = Dispatcher(settings, {})
    payload = {
        "link": f"{settings.public_url}/verify?token=Q2FzacOxYSBkZSBlamVtcGxvLCBubyBzaXJ2ZSBkZSBuYWRh",
        "game_name": "Os xoves", "game_public_id": "x0ves", "winner_name": "Bea", "hours": 3, "deadline": "2026-12-28T20:00:00",
        "from_name": "Xoán", "to_name": "Bea", "square_name": {"es": "Porta do Sol", "gl": "Porta do Sol"}, "price": 270,
        "ends_at": "2026-12-28T20:00:00", "version": "v3.0.0", "n": 2, "result": "accepted",
    }
    for loc in ("es", "gl"):
        user = User(id=1, display_name="Uxía", locale=loc, email="uxia@example.com")
        for kind in (*ACCOUNT_KINDS, *GAME_KINDS, *ADMIN_KINDS):
            note = Notification(kind=kind, payload=payload, user_id=1)
            yield f"{loc}-{kind}", dispatcher.build_message(note, user)
        for which in ("confirm", "approved"):
            req = AccessRequest(display_name="Uxía", locale=loc, email="uxia@example.com", mail=which, mail_link=payload["link"])
            yield f"{loc}-access_{which}", build_message(req, settings)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    settings = Settings(public_url=sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8080")
    for name, message in every_mail(settings):
        (out / f"{name}.html").write_text(as_html(message.mail))
        (out / f"{name}.txt").write_text(f"{message.subject}\n\n{as_text(message.mail)}\n")
    print(f"{len(list(out.glob('*.html')))} e-mails in {out}")
