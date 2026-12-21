# ruff: noqa: F811, F401
import smtplib

from app.models import Role, User
from app.services.email import EmailMessage, SmtpEmailSender
from tests.factories import PASSWORD, make_user
from tests.test_login_protection import _login


def _admin_headers(client, db_session):
    make_user(db_session, "admin@example.org", Role.ADMIN)
    token = _login(client, "admin@example.org").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_unlocks_a_locked_account(client, db_session):
    user = make_user(db_session, "zonal@example.org", Role.ZONAL)
    for _ in range(5):
        _login(client, password="wrong-password-1")
    assert _login(client).status_code == 429
    headers = _admin_headers(client, db_session)
    assert client.post(f"/api/users/{user.id}/unlock", headers=headers).status_code == 200
    assert _login(client).status_code == 200


def test_support_actions_are_admin_only(client, db_session):
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    token = _login(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(f"/api/users/{zonal.id}/unlock", headers=headers).status_code == 403


def test_smtp_sender_uses_starttls_and_login(monkeypatch):
    calls = []

    class FakeSmtp:
        def __init__(self, host, port, timeout=None):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context=None):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user, password))

        def send_message(self, mime):
            calls.append(("send", mime["To"], mime["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    SmtpEmailSender("smtp.gmail.com", 587, "me@gmail.com", "app-pass", "me@gmail.com").send(
        EmailMessage(to="a@b.co", subject="Hola", body="x")
    )
    assert [c[0] for c in calls] == ["connect", "starttls", "login", "send"]
    assert calls[-1] == ("send", "a@b.co", "Hola")


def test_admin_lists_accounts_with_lock_state(client, db_session):
    user = make_user(db_session, "zonal@example.org", Role.ZONAL)
    for _ in range(5):
        _login(client, password="wrong-password-1")
    headers = _admin_headers(client, db_session)
    rows = client.get("/api/users", headers=headers).json()
    assert [r["email"] for r in rows] == ["zonal@example.org"]  # administrators are not listed
    assert rows[0]["is_locked"] is True
    assert db_session.get(User, user.id) is not None


def test_the_logo_travels_inside_the_message_for_smtp_and_resend(monkeypatch):
    import base64
    import json

    import httpx

    from app.services.email import ResendEmailSender
    from app.services.email_templates import compose

    message = compose("a@b.co", "Hola", "Hola", ["texto"])
    assert 'src="cid:logo-row"' in message.html
    assert message.inline_images["logo-row"].startswith(b"\x89PNG")

    sent = {}

    class FakeSmtp:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context=None):
            pass

        def login(self, user, password):
            pass

        def send_message(self, mime):
            sent["mime"] = mime

    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    SmtpEmailSender("smtp.gmail.com", 587, "me@gmail.com", "pw", "me@gmail.com").send(message)
    mime = sent["mime"]
    related = [p for p in mime.walk() if p.get_content_type() == "image/png"]
    assert len(related) == 1 and related[0]["Content-ID"] == "<logo-row>"
    assert mime.get_body(("html",)).get_content().count("cid:logo-row") == 1

    def fake_post(url, headers=None, json=None, timeout=None):
        sent["resend"] = json
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    ResendEmailSender("key", "from@x.co").send(message)
    attachment = sent["resend"]["attachments"][0]
    assert attachment["content_id"] == "logo-row"
    assert base64.b64decode(attachment["content"]).startswith(b"\x89PNG")
    json.dumps(sent["resend"])  # the whole payload is JSON-serialisable
