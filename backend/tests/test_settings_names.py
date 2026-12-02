"""v2.0 renamed the settings prefix: the old names still work through the whole 2.x."""

from ptaspoly_api.settings import OLD_PREFIX, Settings, adopt_old_names


def test_old_names_are_copied_when_the_new_ones_are_missing():
    env = {OLD_PREFIX + "APP_NAME": "Viejo", OLD_PREFIX + "SMTP_HOST": "smtp.old", "PTASPOLY_SMTP_HOST": "smtp.new"}
    found = adopt_old_names(env)
    assert found == [OLD_PREFIX + "APP_NAME", OLD_PREFIX + "SMTP_HOST"]
    assert env["PTASPOLY_APP_NAME"] == "Viejo"
    assert env["PTASPOLY_SMTP_HOST"] == "smtp.new"  # the new name wins


def test_settings_read_the_new_prefix(monkeypatch):
    monkeypatch.setenv("PTASPOLY_APP_NAME", "PtasPoly de prueba")
    assert Settings().app_name == "PtasPoly de prueba"


def test_emails_carry_the_reply_to_address():
    from ptaspoly_api.notifications.base import Message, Recipient
    from ptaspoly_api.notifications.email import EmailNotifier

    notifier = EmailNotifier("smtp.example", 587, "PtasPoly <avisos@ptaspoly.example>", reply_to="hola@ptaspoly.example")
    msg = notifier.build(Recipient(user_id=1, display_name="Ana", locale="es", email="ana@example.com"), Message(title="Te toca", body="Te toca jugar", url="https://ptaspoly.example/"))
    assert msg["Reply-To"] == "hola@ptaspoly.example" and msg["From"] == "PtasPoly <avisos@ptaspoly.example>"
    assert EmailNotifier("smtp.example", 587, "a@b").build(Recipient(user_id=2, display_name="X", locale="es", email="x@y"), Message(title="t", body="b", url="u"))["Reply-To"] is None
