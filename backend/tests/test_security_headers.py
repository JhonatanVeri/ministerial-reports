from tests.factories import login, make_user


def test_api_responses_are_not_sniffed_or_cached(client):
    response = client.get("/api/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"


def test_private_data_is_never_cached(client, db_session):
    make_user(db_session, "someone@example.org")
    headers = login(client, "someone@example.org")
    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
