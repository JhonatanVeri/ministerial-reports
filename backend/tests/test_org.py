import pytest

from app.models import Role
from app.services.email import LogEmailSender, set_email_sender
from tests.factories import (
    assign_pastor,
    assign_zonal,
    login,
    make_church,
    make_user,
    make_zone,
)


@pytest.fixture()
def outbox():
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender.outbox
    set_email_sender(None)


@pytest.fixture()
def world(db_session):
    zone = make_zone(db_session)
    other_zone = make_zone(db_session, "Zona Norte")
    admin = make_user(db_session, "admin@example.org", Role.ADMIN)
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_zonal(db_session, zonal, zone)
    church = make_church(db_session, zone, "Iglesia Central")
    foreign = make_church(db_session, other_zone, "Iglesia Lejana")
    return {
        "zone": zone,
        "other_zone": other_zone,
        "admin": admin,
        "zonal": zonal,
        "church": church,
        "foreign": foreign,
    }


def test_admin_creates_zone_and_duplicate_is_rejected(client, db_session, world):
    headers = login(client, "admin@example.org")
    ok = client.post("/api/zones", headers=headers, json={"name": "Zona Centro"})
    assert ok.status_code == 201
    dup = client.post("/api/zones", headers=headers, json={"name": "Zona Centro"})
    assert dup.status_code == 409


def test_zonal_cannot_create_zones(client, world):
    headers = login(client, "zonal@example.org")
    assert client.post("/api/zones", headers=headers, json={"name": "X zone"}).status_code == 403


def test_zonal_only_sees_own_zone_churches(client, world):
    headers = login(client, "zonal@example.org")
    names = [c["name"] for c in client.get("/api/churches", headers=headers).json()]
    assert names == ["Iglesia Central"]


def test_zonal_cannot_create_church_in_foreign_zone(client, world):
    headers = login(client, "zonal@example.org")
    response = client.post(
        "/api/churches",
        headers=headers,
        json={"zone_id": str(world["other_zone"].id), "name": "Nueva Iglesia"},
    )
    assert response.status_code == 403


def test_zonal_creates_pastor_and_invitation_is_sent(client, world, outbox):
    headers = login(client, "zonal@example.org")
    response = client.post(
        "/api/users",
        headers=headers,
        json={
            "email": "Pastor@Example.org",
            "full_name": "Pastor Uno",
            "role": "pastor",
            "church_id": str(world["church"].id),
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["email"] == "pastor@example.org"
    assert [m.to for m in outbox] == ["pastor@example.org"]


def test_zonal_cannot_create_other_zonal(client, world):
    headers = login(client, "zonal@example.org")
    response = client.post(
        "/api/users",
        headers=headers,
        json={
            "email": "z2@example.org",
            "full_name": "Otro Zonal",
            "role": "zonal",
            "zone_id": str(world["zone"].id),
        },
    )
    assert response.status_code == 403


def test_new_titular_replaces_previous_one(client, db_session, world):
    first = make_user(db_session, "p1@example.org")
    second = make_user(db_session, "p2@example.org")
    assign_pastor(db_session, first, world["church"])
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/churches/{world['church'].id}/assignments",
        headers=headers,
        json={"user_id": str(second.id), "kind": "titular", "start_date": "2026-03-01"},
    )
    assert response.status_code == 201
    first_headers = login(client, "p1@example.org")
    assert client.get("/api/churches", headers=first_headers).json() == []


def test_caretaker_is_refused_while_a_titular_is_active(client, db_session, world):
    titular = make_user(db_session, "p1@example.org")
    other = make_user(db_session, "p2@example.org")
    assign_pastor(db_session, titular, world["church"])
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/churches/{world['church'].id}/assignments",
        headers=headers,
        json={"user_id": str(other.id), "kind": "caretaker"},
    )
    assert response.status_code == 409


def test_zonal_can_be_caretaker_of_a_vacant_church(client, world):
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/churches/{world['church'].id}/assignments",
        headers=headers,
        json={"user_id": str(world["zonal"].id), "kind": "caretaker"},
    )
    assert response.status_code == 201
    directory = client.get(f"/api/churches/{world['church'].id}/directory", headers=headers)
    assert directory.status_code == 200


def test_directory_is_private_to_each_church(client, db_session, world):
    mine = make_user(db_session, "p1@example.org")
    theirs = make_user(db_session, "p2@example.org")
    assign_pastor(db_session, mine, world["church"])
    assign_pastor(db_session, theirs, world["foreign"])
    mine_headers = login(client, "p1@example.org")
    theirs_headers = login(client, "p2@example.org")
    body = {"full_name": "Maria Perez", "document_id": "1010101"}
    # The same person can exist in both churches independently.
    for church, headers in ((world["church"], mine_headers), (world["foreign"], theirs_headers)):
        created = client.post(f"/api/churches/{church.id}/directory", headers=headers, json=body)
        assert created.status_code == 201
    dup = client.post(
        f"/api/churches/{world['church'].id}/directory", headers=mine_headers, json=body
    )
    assert dup.status_code == 409
    cross = client.get(f"/api/churches/{world['foreign'].id}/directory", headers=mine_headers)
    assert cross.status_code == 403


def test_zonal_reads_the_directory_of_their_zone_but_cannot_change_it(client, db_session, world):
    assign_pastor(db_session, make_user(db_session, "p1@example.org"), world["church"])
    mine = login(client, "p1@example.org")
    body = {"full_name": "Ana Perez", "document_id": "123456"}
    created = client.post(f"/api/churches/{world['church'].id}/directory", headers=mine, json=body)
    assert created.status_code == 201
    zonal = login(client, "zonal@example.org")
    url = f"/api/churches/{world['church'].id}/directory"
    listed = client.get(url, headers=zonal)
    assert listed.status_code == 200 and listed.json()[0]["document_id"] == "123456"
    assert client.get(url + "/export", headers=zonal).status_code == 200
    assert client.post(url, headers=zonal, json={**body, "document_id": "999"}).status_code == 403
    outside = client.get(f"/api/churches/{world['foreign'].id}/directory", headers=zonal)
    assert outside.status_code == 403


def test_admin_cannot_read_directories(client, world):
    headers = login(client, "admin@example.org")
    response = client.get(f"/api/churches/{world['church'].id}/directory", headers=headers)
    assert response.status_code == 403


def test_deactivating_a_user_closes_access(client, db_session, world):
    pastor = make_user(db_session, "p1@example.org")
    assign_pastor(db_session, pastor, world["church"])
    pastor_headers = login(client, "p1@example.org")
    admin_headers = login(client, "admin@example.org")
    done = client.post(f"/api/users/{pastor.id}/deactivate", headers=admin_headers)
    assert done.status_code == 200
    assert client.get("/api/auth/me", headers=pastor_headers).status_code == 401


def test_zone_and_church_can_be_renamed_within_permissions(client, world):
    admin = login(client, "admin@example.org")
    zonal = login(client, "zonal@example.org")

    def patch(path, body, headers):
        return client.patch(f"/api/{path}", json=body, headers=headers).status_code

    zone, other = world["zone"], world["other_zone"]
    ok = client.patch(f"/api/zones/{zone.id}", json={"name": "Zona Sur Nueva"}, headers=zonal)
    assert ok.status_code == 200 and ok.json()["name"] == "Zona Sur Nueva"
    assert patch(f"zones/{other.id}", {"name": "Zona Otra"}, zonal) == 403
    assert patch(f"zones/{other.id}", {"name": "Zona Sur Nueva"}, admin) == 409
    assert patch(f"zones/{other.id}", {"name": "Zona Norte 2"}, admin) == 200

    church, foreign = world["church"], world["foreign"]
    body = {"name": "Central Renovada", "place": "Centro"}
    edited = client.patch(f"/api/churches/{church.id}", json=body, headers=zonal)
    assert edited.status_code == 200 and edited.json()["place"] == "Centro"
    assert patch(f"churches/{foreign.id}", {"name": "Otra"}, zonal) == 403
    assert patch(f"churches/{church.id}", {"name": "x"}, zonal) == 422
