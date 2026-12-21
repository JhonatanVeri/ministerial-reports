# ruff: noqa: F811, F401, E501
import re

import pytest

from app.core.config import get_settings
from app.models import Role, User
from app.services.email import LogEmailSender, set_email_sender
from tests.factories import make_user
from tests.test_login_protection import _login


@pytest.fixture
def mail(monkeypatch):
    monkeypatch.setenv("EMAIL_LOGIN_CODE", "true")
    get_settings.cache_clear()
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender
    set_email_sender(None)
    get_settings.cache_clear()


def _code(sender):
    return re.search(r"\b(\d{6})\b", sender.outbox[-1].body).group(1)


def test_password_alone_does_not_open_a_session_and_a_code_is_mailed(client, db_session, mail):
    make_user(db_session, "pastor@example.org", Role.PASTOR)
    first = _login(client, "pastor@example.org")
    assert first.status_code == 401 and first.json()["detail"] == "two_factor_required"
    assert mail.outbox[-1].to == "pastor@example.org"


def test_the_mailed_code_logs_in_once(client, db_session, mail):
    make_user(db_session, "pastor@example.org", Role.PASTOR)
    _login(client, "pastor@example.org")
    code = _code(mail)
    assert _login(client, "pastor@example.org", code=code).status_code == 200
    assert _login(client, "pastor@example.org", code=code).status_code == 401  # consumed


def test_a_wrong_code_is_refused_and_the_real_one_dies_after_too_many_tries(
    client, db_session, mail
):
    user = make_user(db_session, "pastor@example.org", Role.PASTOR)
    _login(client, "pastor@example.org")
    real = _code(mail)
    wrong = "000000" if real != "000000" else "111111"
    for _ in range(4):
        assert _login(client, "pastor@example.org", code=wrong).status_code == 401
    # the account would lock after 5 failures, so clear that counter to isolate the code limit
    row = db_session.get(User, user.id)
    row.failed_logins = 0
    row.login_code_attempts = get_settings().login_code_max_attempts  # the next try is the 6th
    db_session.commit()
    assert _login(client, "pastor@example.org", code=real).status_code == 401


def test_an_expired_code_is_refused(client, db_session, mail):
    from datetime import timedelta

    from app.models.common import utcnow

    user = make_user(db_session, "pastor@example.org", Role.PASTOR)
    _login(client, "pastor@example.org")
    code = _code(mail)
    row = db_session.get(User, user.id)
    row.login_code_expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    assert _login(client, "pastor@example.org", code=code).status_code == 401


def test_asking_again_right_away_does_not_send_a_second_mail(client, db_session, mail):
    make_user(db_session, "pastor@example.org", Role.PASTOR)
    _login(client, "pastor@example.org")
    _login(client, "pastor@example.org")
    assert len(mail.outbox) == 1


def test_a_wrong_password_never_triggers_a_mail(client, db_session, mail):
    make_user(db_session, "pastor@example.org", Role.PASTOR)
    _login(client, "pastor@example.org", password="wrong-password-1")
    assert mail.outbox == []


def _admin(client, db_session):
    make_user(db_session, "admin@example.org", Role.ADMIN)
    token = _login(client, "admin@example.org").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_the_administrator_chooses_who_gets_a_code_and_it_applies_at_once(client, db_session):
    sender = LogEmailSender()
    set_email_sender(sender)
    try:
        make_user(db_session, "pastor@example.org", Role.PASTOR)
        make_user(db_session, "zonal@example.org", Role.ZONAL)
        headers = _admin(client, db_session)
        assert client.get("/api/system/security", headers=headers).json() == {
            "admin": False, "zonal": False, "pastor": False,
        }  # fmt: skip
        assert _login(client, "zonal@example.org").status_code == 200  # nobody is asked yet

        saved = client.put("/api/system/security", json={"zonal": True}, headers=headers)
        assert saved.status_code == 200 and saved.json()["zonal"] is True
        asked = _login(client, "zonal@example.org")
        assert asked.status_code == 401 and asked.json()["detail"] == "two_factor_required"
        assert sender.outbox[-1].to == "zonal@example.org"
        assert _login(client, "pastor@example.org").status_code == 200  # another role
        code = re.search(r"\b(\d{6})\b", sender.outbox[-1].body).group(1)
        assert _login(client, "zonal@example.org", code=code).status_code == 200

        client.put("/api/system/security", json={}, headers=headers)
        assert _login(client, "zonal@example.org").status_code == 200
    finally:
        set_email_sender(None)


def test_only_the_administrator_reads_or_changes_the_policy(client, db_session):
    make_user(db_session, "zonal@example.org", Role.ZONAL)
    token = _login(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/system/security", headers=headers).status_code == 403
    assert (
        client.put("/api/system/security", json={"admin": True}, headers=headers).status_code == 403
    )


def test_a_broken_mail_server_gives_a_clear_error_instead_of_a_crash(
    client, db_session, monkeypatch
):
    class Broken:
        def send(self, message):
            raise OSError("smtp down")

    set_email_sender(Broken())
    try:
        make_user(db_session, "pastor@example.org", Role.PASTOR)
        monkeypatch.setenv("EMAIL_LOGIN_CODE", "true")
        get_settings.cache_clear()
        response = _login(client, "pastor@example.org")
        assert response.status_code == 503 and response.json()["detail"] == "code_not_sent"
    finally:
        set_email_sender(None)
        get_settings.cache_clear()
