from __future__ import annotations

import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

from .base import Delivery, DeliveryResult, Message, Recipient

log = logging.getLogger(__name__)


class EmailNotifier:
    channel = "email"

    def __init__(
        self,
        host: str,
        port: int,
        sender: str,
        user: str = "",
        password: str = "",
        starttls: bool = True,
        use_ssl: bool = False,
        reply_to: str = "",
    ) -> None:
        self.host, self.port, self.sender = host, port, sender
        # replies go here (e.g. hola@…) while the sender is a no-reply address
        self.reply_to = reply_to
        self.user, self.password = user, password
        self.starttls, self.use_ssl = starttls, use_ssl

    def build(self, recipient: Recipient, message: Message) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self.sender
        if self.reply_to:
            msg["Reply-To"] = self.reply_to
        msg["To"] = recipient.email
        msg["Subject"] = message.subject or message.title
        msg["Message-ID"] = make_msgid(domain=self.sender.split("@")[-1].strip(">") or None)
        text = message.email_text or message.body
        msg.set_content(text)
        paragraphs = "".join(
            f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in text.split("\n\n") if p.strip()
        )
        msg.add_alternative(
            "<!doctype html><html><body style=\"font-family:Nunito,Arial,sans-serif;background:#f4ecd8;"
            "color:#3d3833;padding:24px\"><div style=\"max-width:520px;margin:auto;background:#fffaf0;"
            f"border-radius:16px;padding:24px\">{paragraphs}"
            f"<p><a href=\"{html.escape(message.url)}\" style=\"background:#5b7a3a;color:#fff;padding:10px 18px;"
            "border-radius:999px;text-decoration:none\">"
            f"{html.escape(message.extra.get('button', 'Abrir'))}</a></p></div></body></html>",
            subtype="html",
        )
        return msg

    def send(self, recipient: Recipient, message: Message) -> DeliveryResult:
        if not recipient.email:
            return DeliveryResult(Delivery.PERMANENT_FAILURE, "no e-mail address")
        msg = self.build(recipient, message)
        try:
            if self.use_ssl:
                server: smtplib.SMTP = smtplib.SMTP_SSL(
                    self.host, self.port, timeout=15, context=ssl.create_default_context()
                )
            else:
                server = smtplib.SMTP(self.host, self.port, timeout=15)
            with server:
                if self.starttls and not self.use_ssl:
                    server.starttls(context=ssl.create_default_context())
                if self.user:
                    server.login(self.user, self.password)
                server.send_message(msg)
        except smtplib.SMTPRecipientsRefused as exc:
            return DeliveryResult(Delivery.PERMANENT_FAILURE, str(exc)[:200])
        except Exception as exc:
            log.warning("e-mail failed: %s", exc)
            return DeliveryResult(Delivery.RETRY, str(exc)[:200])
        return DeliveryResult(Delivery.OK)
