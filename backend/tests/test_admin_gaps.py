# ruff: noqa: E501
import io

import pytest
from openpyxl import load_workbook
from PIL import Image

from app.models import Role
from app.services.storage import MemoryStorage, set_storage
from tests.factories import (
    assign_pastor,
    assign_zonal,
    login,
    make_church,
    make_user,
    make_zone,
)


@pytest.fixture()
def world(db_session):
    zone, empty = make_zone(db_session), make_zone(db_session, "Zona Vacia")
    admin = make_user(db_session, "admin@example.org", Role.ADMIN)
    old = make_user(db_session, "old@example.org", Role.ZONAL)
    new = make_user(db_session, "new@example.org", Role.ZONAL)
    gone = make_user(db_session, "gone@example.org", Role.ZONAL)
    assign_zonal(db_session, old, zone)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "pastor@example.org")
    assign_pastor(db_session, pastor, church)
    return {"zone": zone, "empty": empty, "admin": admin, "old": old, "new": new, "gone": gone, "church": church, "pastor": pastor}  # fmt: skip


def call(client, method, path, headers, body=None):
    return client.request(method, f"/api{path}", json=body, headers=headers)


def test_zone_list_shows_who_leads_it_and_the_zonal_can_be_replaced_or_ended(client, world):
    admin = login(client, "admin@example.org")
    zones = {z["name"]: z for z in call(client, "GET", "/zones", admin).json()}
    assert zones["Zona Sur"]["zonal_name"] == "Old" and zones["Zona Vacia"]["zonal_name"] is None
    assert (
        call(
            client,
            "POST",
            f"/zones/{world['zone'].id}/zonal",
            admin,
            {"user_id": str(world["new"].id)},
        ).status_code
        == 200
    )
    zones = {z["name"]: z for z in call(client, "GET", "/zones", admin).json()}
    assert zones["Zona Sur"]["zonal_name"] == "New"  # the previous term was closed
    assert call(client, "POST", f"/zones/{world['zone'].id}/zonal/end", admin).status_code == 200
    assert {z["name"]: z for z in call(client, "GET", "/zones", admin).json()}["Zona Sur"][
        "zonal_name"
    ] is None
    assert call(client, "POST", f"/zones/{world['zone'].id}/zonal/end", admin).status_code == 409
    assert (
        call(
            client,
            "POST",
            f"/zones/{world['empty'].id}/zonal",
            admin,
            {"user_id": str(world["gone"].id)},
        ).status_code
        == 200
    )

    deactivated = call(client, "POST", f"/users/{world['gone'].id}/deactivate", admin)
    assert deactivated.status_code == 200
    again = call(
        client,
        "POST",
        f"/zones/{world['zone'].id}/zonal",
        admin,
        {"user_id": str(world["gone"].id)},
    )
    assert again.status_code == 409
    zonal = login(client, "new@example.org")
    assert call(client, "POST", f"/zones/{world['zone'].id}/zonal/end", zonal).status_code == 403


def test_a_zone_is_deactivated_only_without_active_churches_and_blocks_new_work(client, world):
    admin = login(client, "admin@example.org")
    south, empty = world["zone"], world["empty"]
    assert call(client, "POST", f"/zones/{south.id}/deactivate", admin).status_code == 409
    done = call(client, "POST", f"/zones/{empty.id}/deactivate", admin)
    assert done.status_code == 200 and done.json()["is_active"] is False
    zones = {z["name"]: z for z in call(client, "GET", "/zones", admin).json()}
    assert zones["Zona Vacia"]["is_active"] is False
    church = call(client, "POST", "/churches", admin, {"zone_id": str(empty.id), "name": "Nueva"})
    assert church.status_code == 409
    assert (
        call(
            client, "POST", f"/zones/{empty.id}/zonal", admin, {"user_id": str(world["new"].id)}
        ).status_code
        == 409
    )
    assert call(client, "POST", f"/zones/{empty.id}/reactivate", admin).json()["is_active"] is True
    assert (
        call(
            client, "POST", "/churches", admin, {"zone_id": str(empty.id), "name": "Nueva"}
        ).status_code
        == 201
    )
    zonal = login(client, "old@example.org")
    assert call(client, "POST", f"/zones/{empty.id}/deactivate", zonal).status_code == 403


def _picture():
    buffer = io.BytesIO()
    Image.new("RGB", (400, 300), (10, 120, 200)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_gallery_can_be_reordered_and_a_picture_replaced_in_place(client, world):
    set_storage(MemoryStorage())
    admin = login(client, "admin@example.org")
    ids = [
        client.post(
            "/api/login-images",
            data={"slot": "gallery"},
            files={"file": ("a.png", _picture(), "image/png")},
            headers=admin,
        ).json()["id"]
        for _ in range(3)
    ]

    def order():
        listing = client.get("/api/public/login-images").json()
        return [i["id"] for i in listing if i["slot"] == "gallery"]

    assert order() == ids
    flipped = ids[::-1]
    assert call(client, "PUT", "/login-images/order", admin, {"ids": flipped}).status_code == 200
    assert order() == flipped
    assert (
        call(client, "PUT", "/login-images/order", admin, {"ids": flipped[:2]}).status_code == 400
    )
    assert (
        call(client, "PUT", "/login-images/order", admin, {"ids": [flipped[0]] * 3}).status_code
        == 400
    )

    swapped = client.put(
        f"/api/login-images/{flipped[1]}/file",
        files={"file": ("b.png", _picture(), "image/png")},
        headers=admin,
    )
    assert swapped.status_code == 200
    new_id = swapped.json()["id"]
    assert new_id != flipped[1] and order() == [flipped[0], new_id, flipped[2]]
    assert (
        client.put(
            f"/api/login-images/{flipped[1]}/file",
            files={"file": ("b.png", _picture(), "image/png")},
            headers=admin,
        ).status_code
        == 404
    )
    pastor = login(client, "pastor@example.org")
    assert call(client, "PUT", "/login-images/order", pastor, {"ids": []}).status_code == 403


def test_the_directory_can_be_exported_to_excel_without_formulas(client, world):
    pastor = login(client, "pastor@example.org")
    church = world["church"]
    for name, doc in (("Maria Lopez", "001234"), ("=SUM(1+1)", "999")):
        client.post(
            f"/api/churches/{church.id}/directory",
            json={"full_name": name, "document_id": doc},
            headers=pastor,
        )
    response = client.get(f"/api/churches/{church.id}/directory/export", headers=pastor)
    assert response.status_code == 200
    assert "directorio-" in response.headers["content-disposition"]
    rows = list(
        load_workbook(io.BytesIO(response.content)).active.iter_rows(min_row=3, values_only=True)
    )
    assert rows[0] == ("Nombre", "Cédula", "Dirección", "Activo")
    assert ("Maria Lopez", "001234", None, "Sí") in rows  # the leading zeros survive
    assert any(row[0] == "=SUM(1+1)" for row in rows)  # text, never a formula
    # the zonal pastor of the zone may export it too; the admin may not
    zonal = login(client, "old@example.org")
    assert (
        client.get(f"/api/churches/{church.id}/directory/export", headers=zonal).status_code == 200
    )
    admin = login(client, "admin@example.org")
    assert (
        client.get(f"/api/churches/{church.id}/directory/export", headers=admin).status_code == 403
    )
