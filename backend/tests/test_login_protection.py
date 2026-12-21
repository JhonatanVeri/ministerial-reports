from datetime import timedelta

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


def test_secret_encryption_round_trip():
    from app.core.crypto import decrypt, encrypt

    sealed = encrypt("JBSWY3DPEHPK3PXP")
    assert sealed != "JBSWY3DPEHPK3PXP" and decrypt(sealed) == "JBSWY3DPEHPK3PXP"
    assert decrypt("legacy-plain") == "legacy-plain"
