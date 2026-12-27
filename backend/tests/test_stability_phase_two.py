"""Regression tests for the second phase of the forensic audit."""

from datetime import date

import pytest

from app.models import (
    HistoricalTotal,
    PastorAssignment,
    Role,
    Rubro,
    RubroKind,
)
from app.services import reminders
from app.services.assignments import assign_pastor as reassign
from app.services.email import LogEmailSender, set_email_sender
from app.services.official_report import OTHER_ROWS_PER_PAGE, send_page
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


def create(client, headers, church, period="2026-05-01"):
    body = {"church_id": str(church.id), "period": period}
    return client.post("/api/reports", json=body, headers=headers)


def save(client, headers, report, **changes):
    body = {**report["document"], **changes, "version": report["version"]}
    return client.put(f"/api/reports/{report['id']}", json=body, headers=headers)


def service_on(day):
    return {"date": day, "kind": "sunday", "tithes": 0, "offerings": 100_000}


def rubro_for(db_session, zone, **extra):
    values = {
        "zone_id": zone.id,
        "name": "Fondo",
        "kind": RubroKind.PERCENT,
        "value_bp": 1000,
        "is_sent": True,
        "applies_to_all": True,
        "first_period": date(2026, 1, 1),
        **extra,
    }
    rubro = Rubro(**values)
    db_session.add(rubro)
    db_session.commit()
    return rubro


def test_a_received_report_keeps_its_figures(client, db_session, world):
    rubro = rubro_for(db_session, world["zone"])
    pastor, zonal = login(client, "pastor@example.org"), login(client, "zonal@example.org")
    report = create(client, pastor, world["church"]).json()
    report = save(
        client,
        pastor,
        report,
        services=[service_on("2026-05-03")],
        various_offerings=100_000,
    ).json()
    url = f"/api/reports/{report['id']}"
    client.post(f"{url}/submit", headers=pastor)
    client.post(f"{url}/receive", headers=zonal)
    before = client.get(url, headers=pastor).json()["summary"]["total_to_send"]
    edit = {"name": "Fondo", "value_bp": 5000, "applies_to_all": True}
    assert client.patch(f"/api/rubros/{rubro.id}", json=edit, headers=zonal).status_code == 200
    assert client.get(url, headers=pastor).json()["summary"]["total_to_send"] == before


def test_ended_rubros_are_not_copied_nor_ended_twice(client, db_session, world):
    rubro = rubro_for(
        db_session, world["zone"], kind=RubroKind.FREE_AMOUNT, last_period=date(2026, 4, 1)
    )
    zonal = login(client, "zonal@example.org")
    assert client.post(f"/api/rubros/{rubro.id}/end", headers=zonal).status_code == 409
    pastor = login(client, "pastor@example.org")
    assert create(client, pastor, world["church"], "2026-04-01").status_code == 201
    body = {
        "church_id": str(world["church"].id),
        "period": "2026-05-01",
        "copy_from_previous": True,
    }
    may = client.post("/api/reports", json=body, headers=pastor).json()
    assert may["document"]["expenses"] == []
    assert may["carried_balance"] == 0


def test_month_rules_and_pasted_text(client, db_session, world):
    pastor = login(client, "pastor@example.org")
    db_session.add(HistoricalTotal(church_id=world["church"].id, period=date(2026, 4, 1), tithes=1))
    db_session.commit()
    assert create(client, pastor, world["church"], "2026-04-01").status_code == 409
    report = create(client, pastor, world["church"]).json()
    assert save(client, pastor, report, services=[service_on("2001-05-06")]).status_code == 422
    db_session.rollback()
    saved = save(client, pastor, report, pastor_name="Ana\x0b Ruiz\x00")
    assert saved.json()["document"]["pastor_name"] == "Ana Ruiz"
    too_long = {"zone_id": str(world["zone"].id), "name": "Nueva", "place": "x" * 300}
    zonal = login(client, "zonal@example.org")
    assert client.post("/api/churches", json=too_long, headers=zonal).status_code == 422


def test_replacing_a_pastor_the_same_day_leaves_one(db_session, world):
    church = world["church"]
    first = make_user(db_session, "first@example.org")
    second = make_user(db_session, "second@example.org")
    reassign(db_session, church, first, "titular", date(2026, 3, 1))
    reassign(db_session, church, second, "titular", date(2026, 3, 1))
    open_now = [
        a.user_id
        for a in db_session.query(PastorAssignment).filter_by(church_id=church.id)
        if a.end_date is None
    ]
    assert open_now == [second.id]


def test_reminders_reach_deadlines_at_the_edges_of_a_month(client, db_session, world, outbox):
    zonal = login(client, "zonal@example.org")
    body = {"key": "deadline_day", "value": 1, "valid_from": "2026-01-01"}
    url = f"/api/zones/{world['zone'].id}/parameters"
    assert client.put(url, json=body, headers=zonal).status_code == 200
    # three days before 1 June: the report of the month that is still running
    assert reminders.send_due_reminders(db_session, date(2026, 5, 29))["emails"] == 1


def test_long_money_to_send_list_continues_on_more_pages():
    sheets = []

    class Sheet:
        def __getattr__(self, name):
            return lambda *args, **kwargs: None

    class Book:
        paged = True

        def sheet(self, *args, **kwargs):
            sheets.append(args)
            return Sheet()

    lines = [{"name": f"Rubro {n}", "amount": 1} for n in range(OTHER_ROWS_PER_PAGE * 2 + 1)]
    send_page(Book(), date(2026, 5, 1), {"to_send": lines, "total_to_send": len(lines)})
    assert len(sheets) == 3
