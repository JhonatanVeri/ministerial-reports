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
    enabled = client.post("/api/auth/2fa/enable", json={"code": code}, headers=headers)
    assert enabled.status_code == 200 and len(enabled.json()["recovery_codes"]) == 8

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


def _enrol(client, db_session):
    make_user(db_session, "zonal@example.org", Role.ZONAL)
    token = _login(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    secret = client.post("/api/auth/2fa/setup", headers=headers).json()["secret"]
    code = _totp_at(secret, int(time.time() // 30))
    codes = client.post("/api/auth/2fa/enable", json={"code": code}, headers=headers).json()
    return secret, codes["recovery_codes"], headers


def test_totp_secret_is_encrypted_in_the_database(client, db_session):
    secret, _, _ = _enrol(client, db_session)
    stored = db_session.query(User).filter_by(email="zonal@example.org").one().totp_secret
    assert stored.startswith("enc1:") and secret not in stored


def test_a_recovery_code_logs_in_once_and_is_consumed(client, db_session):
    _, codes, _ = _enrol(client, db_session)
    assert _login(client, code=codes[0]).status_code == 200
    assert _login(client, code=codes[0]).status_code == 401  # already used
    assert _login(client, code=codes[1]).status_code == 200


def test_new_recovery_codes_replace_the_old_ones(client, db_session):
    secret, codes, headers = _enrol(client, db_session)
    body = {"password": PASSWORD, "code": _totp_at(secret, int(time.time() // 30))}
    fresh = client.post("/api/auth/2fa/recovery-codes", json=body, headers=headers).json()
    assert set(fresh["recovery_codes"]).isdisjoint(codes)
    assert _login(client, code=codes[0]).status_code == 401
    assert _login(client, code=fresh["recovery_codes"][0]).status_code == 200


def test_two_factor_can_be_disabled_with_a_recovery_code(client, db_session):
    _, codes, headers = _enrol(client, db_session)
    body = {"password": PASSWORD, "code": codes[0]}
    assert client.post("/api/auth/2fa/disable", json=body, headers=headers).status_code == 204
    assert _login(client).status_code == 200


def test_secret_encryption_round_trip():
    from app.core.crypto import decrypt, encrypt

    sealed = encrypt("JBSWY3DPEHPK3PXP")
    assert sealed != "JBSWY3DPEHPK3PXP" and decrypt(sealed) == "JBSWY3DPEHPK3PXP"
    assert decrypt("legacy-plain") == "legacy-plain"
