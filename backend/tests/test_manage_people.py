# ruff: noqa: E501
import pytest

from app.models import Role, User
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
    south, north = make_zone(db_session), make_zone(db_session, "Zona Norte")
    admin = make_user(db_session, "admin@example.org", Role.ADMIN)
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_zonal(db_session, zonal, south)
    mine = make_user(db_session, "mine@example.org")
    pending = make_user(db_session, "pending@example.org", password=None)
    far = make_user(db_session, "far@example.org")
    central, second = make_church(db_session, south), make_church(db_session, south, "Segunda")
    distant = make_church(db_session, north, "Lejana")
    assign_pastor(db_session, mine, central)
    assign_pastor(db_session, pending, second)
    assign_pastor(db_session, far, distant)
    return {
        "admin": admin, "zonal": zonal, "mine": mine, "pending": pending, "far": far,
        "south": south, "central": central, "second": second, "distant": distant,
    }  # fmt: skip


def call(client, method, path, headers, body=None):
    response = client.request(method, f"/api{path}", json=body, headers=headers)
    return response


def edit_body(user, **changes):
    body = {"full_name": user.full_name, "phone": user.phone, "email": user.email}
    return body | changes


def test_zonal_edits_only_pastors_of_their_zone(client, world):
    zonal = login(client, "zonal@example.org")
    mine = world["mine"]
    ok = call(
        client,
        "PATCH",
        f"/users/{mine.id}",
        zonal,
        edit_body(mine, full_name="Nuevo Nombre", phone="3001112233"),
    )
    assert ok.status_code == 200 and ok.json()["full_name"] == "Nuevo Nombre"
    far = world["far"]
    assert (
        call(client, "PATCH", f"/users/{far.id}", zonal, edit_body(far, phone="1")).status_code
        == 404
    )
    other_zonal = world["zonal"]
    assert (
        call(client, "PATCH", f"/users/{other_zonal.id}", zonal, edit_body(other_zonal)).status_code
        == 404
    )


def test_email_changes_follow_the_account_state(client, db_session, world, outbox):
    zonal = login(client, "zonal@example.org")
    admin = login(client, "admin@example.org")
    mine, pending = world["mine"], world["pending"]
    blocked = call(
        client, "PATCH", f"/users/{mine.id}", zonal, edit_body(mine, email="otra@example.org")
    )
    assert blocked.status_code == 403  # in use: a zonal could take it over through a password reset
    fixed = call(
        client, "PATCH", f"/users/{pending.id}", zonal, edit_body(pending, email="Bien@Example.org")
    )
    assert fixed.status_code == 200 and fixed.json()["email"] == "bien@example.org"
    assert [m.to for m in outbox][
        -1
    ] == "bien@example.org"  # the invitation goes to the right place
    clash = call(
        client, "PATCH", f"/users/{pending.id}", admin, edit_body(pending, email="mine@example.org")
    )
    assert clash.status_code == 409
    moved = call(
        client, "PATCH", f"/users/{mine.id}", admin, edit_body(mine, email="nuevo@example.org")
    )
    assert moved.status_code == 200
    db_session.refresh(mine)
    assert mine.session_id is None
    admin_user = world["admin"]
    assert (
        call(client, "PATCH", f"/users/{admin_user.id}", admin, edit_body(admin_user)).status_code
        == 403
    )


def test_zonal_deactivates_and_reactivates_a_pastor(client, db_session, world):
    zonal = login(client, "zonal@example.org")
    mine, far = world["mine"], world["far"]
    assert call(client, "POST", f"/users/{far.id}/deactivate", zonal).status_code == 404
    assert call(client, "POST", f"/users/{mine.id}/deactivate", zonal).status_code == 200
    db_session.refresh(mine)
    assert mine.is_active is False
    assert (
        call(client, "POST", f"/users/{mine.id}/deactivate", zonal).status_code == 200
    )  # idempotent
    listing = call(client, "GET", f"/zones/{world['south'].id}/pastors?inactive=true", zonal).json()
    row = next(p for p in listing if p["user_id"] == str(mine.id))
    assert row["is_active"] is False
    assert all(
        p["user_id"] != str(mine.id)
        for p in call(client, "GET", f"/zones/{world['south'].id}/pastors", zonal).json()
    )
    assert call(client, "POST", f"/users/{mine.id}/reactivate", zonal).status_code == 200
    assert call(client, "POST", f"/users/{mine.id}/reactivate", zonal).status_code == 409
    again = call(client, "GET", f"/zones/{world['south'].id}/pastors", zonal).json()
    assert (
        next(p for p in again if p["user_id"] == str(mine.id))["church_name"] == ""
    )  # assign again


def test_admin_can_reactivate_any_account_and_pending_ones_get_a_new_invitation(
    client, db_session, world, outbox
):
    admin = login(client, "admin@example.org")
    pending = world["pending"]
    assert call(client, "POST", f"/users/{pending.id}/deactivate", admin).status_code == 200
    sent = len(outbox)
    assert call(client, "POST", f"/users/{pending.id}/reactivate", admin).status_code == 200
    assert len(outbox) == sent + 1
    assert db_session.get(User, pending.id).is_active is True


def test_deactivating_a_church_closes_its_pastors_and_hides_it(client, world):
    zonal = login(client, "zonal@example.org")
    mine = login(client, "mine@example.org")
    central = world["central"]
    body = {"name": central.name, "place": central.place, "is_active": False}
    assert call(client, "PATCH", f"/churches/{central.id}", zonal, body).status_code == 200
    names = [c["name"] for c in call(client, "GET", "/churches", zonal).json()]
    assert central.name not in names
    everything = call(client, "GET", "/churches?include_inactive=true", zonal).json()
    assert next(c for c in everything if c["name"] == central.name)["is_active"] is False
    assert call(client, "GET", "/churches?mine=true", mine).json() == []
    pastors = call(client, "GET", f"/zones/{world['south'].id}/pastors", zonal).json()
    assert next(p for p in pastors if p["full_name"] == "Mine")["church_name"] == ""
    blocked = call(
        client,
        "POST",
        f"/churches/{central.id}/assignments",
        zonal,
        {"user_id": str(world["mine"].id)},
    )
    assert blocked.status_code == 409

    back = call(client, "PATCH", f"/churches/{central.id}", zonal, body | {"is_active": True})
    assert back.status_code == 200 and back.json()["is_active"] is True
    ok = call(
        client,
        "POST",
        f"/churches/{central.id}/assignments",
        zonal,
        {"user_id": str(world["mine"].id)},
    )
    assert ok.status_code in (200, 201)
    assert [c["name"] for c in call(client, "GET", "/churches?mine=true", mine).json()] == [
        central.name
    ]


def test_zonal_changes_the_pastor_of_a_church(client, world):
    zonal = login(client, "zonal@example.org")
    second, mine = world["second"], world["mine"]
    moved = call(
        client, "POST", f"/churches/{second.id}/assignments", zonal, {"user_id": str(mine.id)}
    )
    assert moved.status_code in (200, 201)
    pastors = call(client, "GET", f"/zones/{world['south'].id}/pastors", zonal).json()
    by_church = {p["church_name"]: p["full_name"] for p in pastors}
    assert by_church["Segunda"] == "Mine"
    assert "Iglesia Central" not in by_church  # he moved, he does not duplicate
    assert next(p for p in pastors if p["full_name"] == "Pending")["church_name"] == ""
