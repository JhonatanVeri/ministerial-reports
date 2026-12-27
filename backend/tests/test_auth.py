import pytest

from app.core.security import create_invitation_token
from app.services.email import LogEmailSender, set_email_sender
from tests.factories import PASSWORD, login, make_user


@pytest.fixture()
def outbox():
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender.outbox
    set_email_sender(None)


def test_login_and_me(client, db_session):
    make_user(db_session, "ana@example.org")
    headers = login(client, "ana@example.org")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "ana@example.org"


def test_login_rejects_wrong_password_and_unknown_user(client, db_session):
    make_user(db_session, "ana@example.org")
    wrong = client.post("/api/auth/login", json={"email": "ana@example.org", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"email": "x@example.org", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_protected_route_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_only_latest_session_is_valid(client, db_session):
    make_user(db_session, "ana@example.org")
    first = login(client, "ana@example.org")
    second = login(client, "ana@example.org")
    assert client.get("/api/auth/me", headers=first).status_code == 401
    assert client.get("/api/auth/me", headers=second).status_code == 200


def test_logout_invalidates_token(client, db_session):
    make_user(db_session, "ana@example.org")
    headers = login(client, "ana@example.org")
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_invitation_sets_password_once(client, db_session):
    user = make_user(db_session, "new@example.org", password=None)
    token = create_invitation_token(user.id, user.email)
    body = {"token": token, "new_password": "Brand-new-pass1"}
    first = client.post("/api/auth/invitation/accept", json=body)
    assert first.status_code == 200
    assert first.json()["user"]["email"] == "new@example.org"
    assert client.post("/api/auth/invitation/accept", json=body).status_code == 400


def test_invitation_rejects_weak_password(client, db_session):
    user = make_user(db_session, "new@example.org", password=None)
    token = create_invitation_token(user.id, user.email)
    response = client.post(
        "/api/auth/invitation/accept", json={"token": token, "new_password": "short1"}
    )
    assert response.status_code == 422


def test_forgot_password_does_not_reveal_accounts(client, db_session, outbox):
    make_user(db_session, "ana@example.org")
    known = client.post("/api/auth/forgot-password", json={"email": "ana@example.org"})
    unknown = client.post("/api/auth/forgot-password", json={"email": "ghost@example.org"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [m.to for m in outbox] == ["ana@example.org"]


def test_reset_password_link_is_single_use(client, db_session, outbox):
    make_user(db_session, "ana@example.org")
    client.post("/api/auth/forgot-password", json={"email": "ana@example.org"})
    token = outbox[0].body.split("token=")[1].split()[0]
    body = {"token": token, "new_password": "Another-pass-99"}
    assert client.post("/api/auth/reset-password", json=body).status_code == 204
    assert client.post("/api/auth/reset-password", json=body).status_code == 400
    login(client, "ana@example.org", "Another-pass-99")


def test_change_password_requires_current_one(client, db_session):
    make_user(db_session, "ana@example.org")
    headers = login(client, "ana@example.org")
    bad = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": "wrong", "new_password": "Fresh-pass-12345"},
    )
    assert bad.status_code == 400
    good = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": "Fresh-pass-12345"},
    )
    assert good.status_code == 204
    login(client, "ana@example.org", "Fresh-pass-12345")


def test_accepting_the_data_notice_is_recorded_once(client, db_session):
    from tests.factories import login, make_user

    user = make_user(db_session, "pastor@example.org")
    user.data_notice_accepted_at = None
    db_session.commit()
    headers = login(client, "pastor@example.org")
    assert client.get("/api/auth/me", headers=headers).json()["data_notice_accepted_at"] is None
    first = client.post("/api/auth/accept-data-notice", headers=headers).json()
    assert first["data_notice_accepted_at"] is not None
    again = client.post("/api/auth/accept-data-notice", headers=headers).json()
    # SQLite drops the timezone, PostgreSQL keeps it; compare the instant only
    assert again["data_notice_accepted_at"].rstrip("Z") == first["data_notice_accepted_at"].rstrip(
        "Z"
    )
