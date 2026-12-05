# ruff: noqa: F811, F401
import smtplib

from app.models import Role, User
from app.services.email import EmailMessage, SmtpEmailSender
from tests.factories import PASSWORD, make_user
from tests.test_login_protection import _enrol, _login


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


def test_admin_resets_two_factor_for_a_user_who_lost_the_phone(client, db_session):
    _enrol(client, db_session)
    zonal = db_session.query(User).filter_by(email="zonal@example.org").one()
    assert _login(client).status_code == 401  # needs the code
    headers = _admin_headers(client, db_session)
    out = client.post(f"/api/users/{zonal.id}/reset-2fa", headers=headers)
    assert out.status_code == 200 and out.json()["totp_enabled"] is False
    assert _login(client).status_code == 200


def test_support_actions_are_admin_only(client, db_session):
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    token = _login(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(f"/api/users/{zonal.id}/unlock", headers=headers).status_code == 403
    assert client.post(f"/api/users/{zonal.id}/reset-2fa", headers=headers).status_code == 403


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


def test_admin_lists_accounts_with_lock_and_two_factor_state(client, db_session):
    user = make_user(db_session, "zonal@example.org", Role.ZONAL)
    for _ in range(5):
        _login(client, password="wrong-password-1")
    headers = _admin_headers(client, db_session)
    rows = client.get("/api/users", headers=headers).json()
    assert [r["email"] for r in rows] == ["zonal@example.org"]  # administrators are not listed
    assert rows[0]["is_locked"] is True and rows[0]["totp_enabled"] is False
    assert db_session.get(User, user.id) is not None
