# ruff: noqa: F811, F401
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


def test_config_endpoint_reports_the_mode(client, mail):
    assert client.get("/api/auth/config").json() == {"email_login_code": True}
