# ruff: noqa: F811  (the imported pytest fixtures are used as argument names)
"""Regression tests for concurrency, send validation and cross-role permissions."""

import pytest
from fastapi import HTTPException
from sqlalchemy import update

from app.models import Report, Role, User
from app.schemas.report import ReportUpdate
from app.services import reports as report_service
from tests.factories import assign_pastor, assign_zonal, login, make_church, make_user, make_zone
from tests.test_reports import create, outbox, valid_document, world  # noqa: F401


def saved_report(client, world):
    pastor = login(client, "pastor@example.org")
    report = create(client, pastor, world["church"])
    saved = client.put(f"/api/reports/{report['id']}", headers=pastor, json=valid_document(1))
    return pastor, saved.json()


def test_stale_object_cannot_overwrite_a_newer_version(client, world, db_session):
    _, report = saved_report(client, world)
    row = db_session.query(Report).one()
    user = db_session.get(User, row.created_by)
    # Another request saves after this one already loaded the report.
    db_session.execute(
        update(Report).values(version=report["version"] + 1),
        execution_options={"synchronize_session": False},
    )
    db_session.commit()
    assert row.version == report["version"]  # still stale in memory
    payload = ReportUpdate.model_validate(valid_document(report["version"]))
    with pytest.raises(HTTPException) as error:
        report_service.update_report(db_session, user, row, payload)
    assert error.value.status_code == 409


def test_sent_report_cannot_be_left_inconsistent(client, world):
    pastor, report = saved_report(client, world)
    url = f"/api/reports/{report['id']}"
    assert client.post(f"{url}/submit", headers=pastor).status_code == 200

    broken = valid_document(report["version"]) | {"various_offerings": 1}
    assert client.put(url, headers=pastor, json=broken).status_code == 422
    empty = valid_document(report["version"]) | {"services": []}
    assert client.put(url, headers=pastor, json=empty).status_code == 422

    current = client.get(url, headers=pastor).json()
    assert current["version"] == report["version"]
    assert current["summary"]["is_consistent"] and current["document"]["services"]


def test_zonal_cannot_move_a_titular_from_another_zone(client, world, db_session):
    other_zone = make_zone(db_session, "Zona Norte")
    other_church = make_church(db_session, other_zone, "Iglesia Norte")
    outsider = make_user(db_session, "norte@example.org")
    assign_pastor(db_session, outsider, other_church)
    zonal = login(client, "zonal@example.org")
    url = f"/api/churches/{world['church'].id}/assignments"

    response = client.post(url, headers=zonal, json={"user_id": str(outsider.id)})
    assert response.status_code == 403

    # an administrator can still move pastors between zones
    make_user(db_session, "admin@example.org", Role.ADMIN)
    admin = login(client, "admin@example.org")
    assert client.post(url, headers=admin, json={"user_id": str(outsider.id)}).status_code == 201


def test_only_the_administrator_connects_the_zone_drive(client, world, db_session):
    make_user(db_session, "admin@example.org", Role.ADMIN)
    other_zonal = make_user(db_session, "otro@example.org", Role.ZONAL)
    assign_zonal(db_session, other_zonal, make_zone(db_session, "Zona Norte"))
    url = f"/api/zones/{world['zone'].id}/drive"
    body = {"refresh_token": "refresh-token-123456", "folder_id": "folder123"}

    for email, expected in [
        ("zonal@example.org", 403),
        ("otro@example.org", 403),
        ("admin@example.org", 200),
    ]:
        assert client.put(url, headers=login(client, email), json=body).status_code == expected


def test_mine_lists_only_the_churches_the_user_pastors(client, world):
    zonal = login(client, "zonal@example.org")
    assert len(client.get("/api/churches", headers=zonal).json()) == 2
    assert client.get("/api/churches?mine=true", headers=zonal).json() == []
    pastor = login(client, "pastor@example.org")
    names = [c["name"] for c in client.get("/api/churches?mine=true", headers=pastor).json()]
    assert names == ["Iglesia Central"]
