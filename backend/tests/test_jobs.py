from datetime import date

import pytest

from app.models import Role
from app.services.email import LogEmailSender, set_email_sender
from app.services.reminders import send_due_reminders
from tests.factories import assign_pastor, assign_zonal, make_church, make_user, make_zone


@pytest.fixture()
def outbox():
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender.outbox
    set_email_sender(None)


@pytest.fixture()
def setup(db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "pastor@example.org")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_pastor(db_session, pastor, church)
    assign_zonal(db_session, zonal, zone)
    return church


def test_reminder_three_days_before_the_deadline(db_session, setup, outbox):
    # The October report is due on 5 November.
    result = send_due_reminders(db_session, today=date(2026, 11, 2))
    assert result["emails"] == 1
    assert outbox[0].to == "pastor@example.org"
    assert "vence en 3 días" in outbox[0].subject


def test_no_reminder_on_other_days(db_session, setup, outbox):
    assert send_due_reminders(db_session, today=date(2026, 11, 3))["emails"] == 0
    assert outbox == []


def test_late_reminder_also_warns_the_zonal(db_session, setup, outbox):
    send_due_reminders(db_session, today=date(2026, 11, 8))
    assert sorted(m.to for m in outbox) == ["pastor@example.org", "zonal@example.org"]
    assert "atrasado 3 días" in outbox[0].subject


def test_jobs_require_the_shared_token(client):
    assert client.post("/api/jobs/reminders").status_code == 401
    wrong = client.post("/api/jobs/reminders", headers={"Authorization": "Bearer nope"})
    assert wrong.status_code == 401
    right = client.post("/api/jobs/reminders", headers={"Authorization": "Bearer jobs-test-token"})
    assert right.status_code == 200
