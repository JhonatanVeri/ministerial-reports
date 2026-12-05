import time
from datetime import timedelta

from app.core.security import _totp_at, new_totp_secret, verify_totp
from app.models import Role, User
from app.models.common import utcnow
from tests.factories import PASSWORD, make_user


def _login(client, email="zonal@example.org", password=PASSWORD, **extra):
    return client.post("/api/auth/login", json={"email": email, "password": password, **extra})


def test_account_is_locked_after_repeated_failures(client, db_session):
    make_user(db_session, "zonal@example.org", Role.ZONAL)
    for _ in range(5):
        assert _login(client, password="wrong-password-1").status_code == 401
    locked = _login(client)  # even the right password is refused while locked
    assert locked.status_code == 429


def test_lock_expires_and_counter_resets_on_success(client, db_session):
    user = make_user(db_session, "zonal@example.org", Role.ZONAL)
    for _ in range(5):
        _login(client, password="wrong-password-1")
    user = db_session.get(User, user.id)
    user.locked_until = utcnow() - timedelta(minutes=1)
    db_session.commit()
    assert _login(client).status_code == 200
    assert db_session.get(User, user.id).failed_logins == 0


def test_totp_matches_the_rfc_6238_vector():
    # RFC 6238 test secret "12345678901234567890" at T=59 s -> 94287082 (last 6 digits)
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert verify_totp(secret, "287082", now=59, window=0)
    assert not verify_totp(secret, "000000", now=59, window=0)


def test_two_factor_enrolment_and_login(client, db_session):
    make_user(db_session, "zonal@example.org", Role.ZONAL)
    token = _login(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    setup = client.post("/api/auth/2fa/setup", headers=headers).json()
    assert setup["uri"].startswith("otpauth://totp/")

    assert (
        client.post("/api/auth/2fa/enable", json={"code": "000000"}, headers=headers).status_code
        == 400
    )
    code = _totp_at(setup["secret"], int(time.time() // 30))
    assert (
        client.post("/api/auth/2fa/enable", json={"code": code}, headers=headers).status_code == 204
    )

    missing = _login(client)
    assert missing.status_code == 401 and missing.json()["detail"] == "two_factor_required"
    assert _login(client, code="000000").status_code == 401
    assert _login(client, code=_totp_at(setup["secret"], int(time.time() // 30))).status_code == 200


def test_pastors_cannot_enable_two_factor(client, db_session):
    make_user(db_session, "pastor@example.org", Role.PASTOR)
    token = _login(client, "pastor@example.org").json()["access_token"]
    response = client.post("/api/auth/2fa/setup", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_a_generated_secret_verifies_its_own_current_code():
    secret = new_totp_secret()
    assert verify_totp(secret, _totp_at(secret, int(time.time() // 30)))
    assert not verify_totp(secret, "abcdef")
