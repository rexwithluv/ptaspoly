"""How every e-mail looks (v3): one design, with the colours of the traditional theme.

E-mail programs are not browsers: a table and inline styles are what Gmail, Outlook and iPhone all
understand, and the dark colours go in the head for the ones that read them. The button says what it does;
its address is written at the end too, in case the button does not work. The logo is a picture of the app's
own server; where pictures are blocked, the name next to it says the same.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

from ..i18n import t
from ..settings import Settings


@dataclass
class Mail:
    lang: str
    app: str
    home: str  # the public address of the app
    title: str
    greeting: str
    paragraphs: list[str]
    button: str
    url: str
    fallback: str
    signature: str
    note: str = ""  # under the button, in small letters: how long the link lasts, what to do if it was not you
    footer: str = ""


def compose(settings: Settings, loc: str, name: str, title: str, body: str, button: str, url: str,
            note: str = "", footer: str = "") -> Mail:
    app = settings.app_name
    return Mail(lang="gl" if loc == "gl" else "es", app=app, home=settings.public_url, title=title,
                greeting=t(loc, "email.greeting", name=name), paragraphs=[p for p in body.split("\n\n") if p.strip()],
                button=button, url=url, fallback=t(loc, "email.fallback"), signature=t(loc, "email.signature", app=app),
                note=note, footer=footer)


def as_text(m: Mail) -> str:
    """The same without design, for whoever reads plain text."""
    parts = [m.greeting, *m.paragraphs, f"{m.button}:\n{m.url}", m.note, m.signature, m.footer]
    return "\n\n".join(p for p in parts if p)


_SERIF = "font-family:Georgia,'Times New Roman',serif"
_DARK = """
@media (prefers-color-scheme: dark) {
  .ground { background: #2a1f17 !important; }
  .paper { background: #3a2c22 !important; border-color: #100b08 !important; }
  .ink { color: #f3ead2 !important; }
  .soft, .soft a { color: #cdbb9a !important; }
  .rule { border-color: #5a4635 !important; }
  .go { background: #d9a441 !important; border-color: #100b08 !important; }
  .go a { color: #2a1f17 !important; }
}
"""


def as_html(m: Mail) -> str:
    def p(text: str, cls: str = "ink", style: str = "margin:0 0 16px;font-size:17px;line-height:1.5;color:#1f1a14") -> str:
        return f'<p class="{cls}" style="{style}">{escape(text).replace(chr(10), "<br>")}</p>'

    small = "margin:0 0 12px;font-size:14px;line-height:1.5;color:#4d4236"
    url, home = escape(m.url), escape(m.home)
    # the first line that the list of messages shows next to the subject
    preview = escape(m.paragraphs[0] if m.paragraphs else m.title)
    return f"""<!doctype html>
<html lang="{m.lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark">
<title>{escape(m.title)}</title>
<style>{_DARK}</style>
</head>
<body class="ground" style="margin:0;padding:0;background:#cdb98f;{_SERIF}">
<div style="display:none;max-height:0;overflow:hidden">{preview}</div>
<table role="presentation" class="ground" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#cdb98f">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" class="paper" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:520px;background:#f6eedb;border:2px solid #1f1a14;border-radius:6px">
<tr><td class="rule" style="padding:16px 24px;border-bottom:1px solid #d7c7a1">
<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
<td style="padding-right:10px"><img src="{home}/icons/icon-192.png" width="36" height="36" alt="" style="display:block;border:0"></td>
<td class="ink" style="{_SERIF};font-size:22px;font-weight:bold;color:#1f1a14">{escape(m.app)}</td>
</tr></table>
</td></tr>
<tr><td style="padding:24px;{_SERIF}">
<h1 class="ink" style="margin:0 0 16px;font-size:26px;line-height:1.2;color:#1f1a14">{escape(m.title)}</h1>
{p(m.greeting)}
{"".join(p(x) for x in m.paragraphs)}
<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:8px 0 24px"><tr>
<td class="go" align="center" bgcolor="#8c1c2c" style="background:#8c1c2c;border:2px solid #1f1a14;border-radius:6px">
<a href="{url}" style="display:inline-block;padding:14px 24px;{_SERIF};font-size:17px;font-weight:bold;color:#f6eedb;text-decoration:none">{escape(m.button)}</a>
</td></tr></table>
{p(m.note, "soft", small) if m.note else ""}
{p(m.signature)}
</td></tr>
<tr><td class="rule" style="padding:16px 24px 8px;border-top:1px solid #d7c7a1;{_SERIF}">
{p(m.footer, "soft", small) if m.footer else ""}
<p class="soft" style="{small};word-break:break-all">{escape(m.fallback)}<br><a href="{url}" style="color:#4d4236">{url}</a></p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""
