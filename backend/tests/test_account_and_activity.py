from app.models import Role
from app.services.email import LogEmailSender, set_email_sender
from tests.factories import (
    PASSWORD,
    assign_pastor,
    assign_zonal,
    login,
    make_church,
    make_user,
    make_zone,
)


def _setup(db):
    south, north = make_zone(db, "Sur"), make_zone(db, "Norte")
    church, other = make_church(db, south, "Central"), make_church(db, north, "Lejana")
    make_user(db, "admin@example.org", Role.ADMIN)
    zonal = make_user(db, "zonal@example.org", Role.ZONAL)
    assign_zonal(db, zonal, south)
    mine = make_user(db, "mine@example.org", password=None)
    theirs = make_user(db, "theirs@example.org", password=None)
    assign_pastor(db, mine, church)
    assign_pastor(db, theirs, other)
    return south, north, mine, theirs


def test_profile_update_and_last_login(client, db_session):
    make_user(db_session, "p@example.org")
    agent = {"user-agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/130.0 Safari/537.36"}
    response = client.post(
        "/api/auth/login", json={"email": "p@example.org", "password": PASSWORD}, headers=agent
    )
    assert response.json()["user"]["last_login_device"] == "Chrome en Windows"
    auth = {"Authorization": f"Bearer {response.json()['access_token']}"}
    updated = client.patch(
        "/api/auth/me", json={"full_name": "  Nuevo Nombre ", "phone": "300"}, headers=auth
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Nuevo Nombre"
    assert updated.json()["email"] == "p@example.org"
    assert client.patch("/api/auth/me", json={"full_name": "a"}, headers=auth).status_code == 422


def test_zonal_only_reaches_pastors_of_their_zone(client, db_session):
    south, north, mine, theirs = _setup(db_session)
    set_email_sender(LogEmailSender())
    zonal = login(client, "zonal@example.org")
    listed = client.get(f"/api/zones/{south.id}/pastors", headers=zonal).json()
    assert [p["email"] for p in listed] == ["mine@example.org"]
    assert listed[0]["pending_invitation"] is True
    assert client.get(f"/api/zones/{north.id}/pastors", headers=zonal).status_code == 403
    resend = "/api/users/{}/resend-invitation"
    assert client.post(resend.format(mine.id), headers=zonal).status_code == 202
    assert client.post(resend.format(theirs.id), headers=zonal).status_code == 404


def test_activity_is_scoped_by_role(client, db_session):
    south, north, mine, theirs = _setup(db_session)
    admin = login(client, "admin@example.org")
    client.post("/api/zones", json={"name": "Oriente"}, headers=admin)
    client.post(f"/api/users/{theirs.id}/deactivate", headers=admin)
    seen = [e["action"] for e in client.get("/api/activity", headers=admin).json()]
    assert seen == ["user_deactivated", "zone_created"]
    zonal = login(client, "zonal@example.org")
    client.post("/api/churches", json={"zone_id": str(south.id), "name": "=Nueva"}, headers=zonal)
    entries = client.get("/api/activity", headers=zonal).json()
    assert [e["target"] for e in entries] == ["=Nueva"]
    export = client.get("/api/activity/export", headers=zonal)
    assert export.status_code == 200 and export.content[:2] == b"PK"
    make_user(db_session, "p@example.org")
    pastor = login(client, "p@example.org")
    assert client.get("/api/activity", headers=pastor).status_code == 403


def test_system_status_is_for_the_administrator(client, db_session):
    _setup(db_session)
    sender = LogEmailSender()
    set_email_sender(sender)
    zonal = login(client, "zonal@example.org")
    assert client.get("/api/system/status", headers=zonal).status_code == 403
    admin = login(client, "admin@example.org")
    checks = client.get("/api/system/status", headers=admin).json()
    assert [c["ok"] for c in checks] == [
        True,
        False,
        False,
        True,
        False,
    ]  # no e-mail, storage or backup
    assert client.post("/api/system/test-email", headers=admin).status_code == 202
    assert sender.outbox[-1].to == "admin@example.org"
