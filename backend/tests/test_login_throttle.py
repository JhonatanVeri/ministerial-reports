from app.core.config import get_settings


def _try(client, email, password="wrong-password-123", ip="10.0.0.1"):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"x-forwarded-for": ip},
    )


def test_unknown_email_is_limited_like_a_known_one(client):
    limit = get_settings().max_failed_logins
    for _ in range(limit):
        assert _try(client, "nobody@example.org").status_code == 401
    assert _try(client, "nobody@example.org").status_code == 429
    # another address is not affected by that e-mail's lock only through the e-mail key,
    # but the lock follows the e-mail: the same response as for an existing account
    assert _try(client, "nobody@example.org", ip="10.0.0.2").status_code == 429
    assert _try(client, "someone-else@example.org", ip="10.0.0.3").status_code == 401


def test_one_address_trying_many_emails_is_blocked(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "ip_max_failed_logins", 4)
    for number in range(4):
        assert _try(client, f"user{number}@example.org", ip="10.9.9.9").status_code == 401
    assert _try(client, "another@example.org", ip="10.9.9.9").status_code == 429
    assert _try(client, "another@example.org", ip="10.1.1.1").status_code == 401
