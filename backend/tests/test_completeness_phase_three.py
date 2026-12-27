"""Regression tests for the third phase of the forensic audit."""

from datetime import date

import pytest

from app.main import check_production
from app.models import DirectoryEntry, Role
from app.services.analytics import analytics
from app.services.email import LogEmailSender, set_email_sender
from tests.factories import assign_pastor, assign_zonal, login, make_church, make_user, make_zone


@pytest.fixture()
def outbox():
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender.outbox
    set_email_sender(None)


@pytest.fixture()
def world(db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "pastor@example.org")
    assign_pastor(db_session, pastor, church)
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_zonal(db_session, zonal, zone)
    return {"zone": zone, "church": church, "pastor": pastor}


def test_a_person_can_be_erased_from_the_directory(client, db_session, world):
    headers = login(client, "pastor@example.org")
    url = f"/api/churches/{world['church'].id}/directory"
    body = {"full_name": "  Maria Perez  ", "document_id": "1010101"}
    person = client.post(url, json=body, headers=headers).json()
    assert person["full_name"] == "Maria Perez"
    assert client.delete(f"{url}/{person['id']}", headers=headers).status_code == 204
    assert db_session.query(DirectoryEntry).count() == 0


def test_personal_data_waits_for_the_notice(client, db_session, world):
    world["pastor"].data_notice_accepted_at = None
    db_session.commit()
    headers = login(client, "pastor@example.org")
    assert client.get("/api/reports", headers=headers).status_code == 403
    client.post("/api/auth/accept-data-notice", headers=headers)
    assert client.get("/api/reports", headers=headers).status_code == 200


def test_the_old_address_hears_about_a_new_one(client, db_session, world, outbox):
    make_user(db_session, "admin@example.org", Role.ADMIN)
    headers = login(client, "admin@example.org")
    body = {"full_name": "Pastor", "email": "other@example.org"}
    url = f"/api/users/{world['pastor'].id}"
    assert client.patch(url, json=body, headers=headers).status_code == 200
    assert "pastor@example.org" in [message.to for message in outbox]


def test_months_before_a_church_existed_owe_no_report(client, db_session, world):
    data = analytics(db_session, world["zone"].id, date(2023, 1, 1), date(2023, 3, 1))
    assert [month["counts"]["expected"] for month in data["series"]] == [0, 0, 0]


def test_extreme_values_are_refused(client, db_session, world):
    headers = login(client, "zonal@example.org")
    url = f"/api/zones/{world['zone'].id}/overview?period=9999-12-01"
    assert client.get(url, headers=headers).status_code == 422
    jobs = {"Authorization": "Bearer jobs-test-token"}
    stale = client.get("/api/jobs/attachments/stale?days=999999999", headers=jobs)
    assert stale.status_code == 422


def test_production_reports_development_defaults_without_stopping(monkeypatch, caplog):
    from app.core.config import Settings

    monkeypatch.setenv("VERCEL_ENV", "production")
    check_production(Settings(email_backend="log"))
    assert "EMAIL_BACKEND" in caplog.text
