"""Copying the previous month and the refusals of the review workflow."""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models import PastorAssignment, Role
from app.models.common import today_local
from app.services.parameters import next_month, previous_month
from tests.factories import assign_pastor, assign_zonal, login, make_church, make_user, make_zone

PERIOD = today_local().replace(day=1)
BEFORE = previous_month(PERIOD)


@pytest.fixture()
def world(db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "pastor@example.org")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_pastor(db_session, pastor, church)
    assign_zonal(db_session, zonal, zone)
    return {"zone": zone, "church": church, "pastor": pastor}


def new_report(client, headers, church, period, copy=False):
    return client.post(
        "/api/reports",
        headers=headers,
        json={
            "church_id": str(church.id),
            "period": period.isoformat(),
            "copy_from_previous": copy,
        },
    )


def fill(client, headers, report, **extra):
    body = {
        "version": report["version"],
        "various_offerings": 200_000,
        "services": [
            {"date": report["period"], "adults": 40, "tithes": 500_000, "offerings": 200_000}
        ],
        "donors": [{"full_name": "Maria Perez", "document_id": "1010101", "amount": 500_000}],
        "expenses": [{"name": "Electricity", "amount": 80_000, "is_sent": False}],
        **extra,
    }
    return client.put(f"/api/reports/{report['id']}", headers=headers, json=body)


def previous_report(client, headers, church):
    report = new_report(client, headers, church, BEFORE).json()
    return fill(client, headers, report).json()


def test_copying_brings_donors_expenses_and_the_balance(client, world):
    headers = login(client, "pastor@example.org")
    old = previous_report(client, headers, world["church"])
    copied = new_report(client, headers, world["church"], PERIOD, copy=True).json()
    document = copied["document"]
    assert [(d["full_name"], d["amount"]) for d in document["donors"]] == [("Maria Perez", 500_000)]
    assert ("Electricity", 80_000) in [(e["name"], e["amount"]) for e in document["expenses"]]
    assert document["services"] == []  # the services are written every month
    assert document["previous_balance"] == old["summary"]["cash_balance"]


def test_a_new_pastor_inherits_names_of_expenses_but_no_figures(client, db_session, world):
    old_headers = login(client, "pastor@example.org")
    previous_report(client, old_headers, world["church"])
    term = db_session.scalar(select(PastorAssignment))
    term.end_date = PERIOD - timedelta(days=1)
    newcomer = make_user(db_session, "new@example.org")
    assign_pastor(db_session, newcomer, world["church"], start=PERIOD)

    headers = login(client, "new@example.org")
    copied = new_report(client, headers, world["church"], PERIOD, copy=True).json()
    assert copied["document"]["donors"] == []
    assert [(e["name"], e["amount"]) for e in copied["document"]["expenses"]] == [
        ("Electricity", 0)
    ]


@pytest.mark.parametrize(
    ("period", "status"),
    [
        (PERIOD + timedelta(days=1), 400),  # not the first day of a month
        (next_month(PERIOD), 400),  # a future month
        (date(2023, 1, 1), 403),  # before the pastor arrived
    ],
)
def test_periods_that_cannot_be_reported(client, world, period, status):
    headers = login(client, "pastor@example.org")
    assert new_report(client, headers, world["church"], period).status_code == status


def test_steps_of_the_review_cannot_be_skipped_or_repeated(client, world):
    pastor = login(client, "pastor@example.org")
    report = new_report(client, pastor, world["church"], PERIOD).json()
    report = fill(client, pastor, report).json()
    zonal = login(client, "zonal@example.org")
    url = f"/api/reports/{report['id']}"
    # a draft can be neither received nor returned
    assert client.post(f"{url}/receive", headers=zonal).status_code == 409
    returned = client.post(f"{url}/return", headers=zonal, json={"text": "Fix it"})
    assert returned.status_code == 409
    pastor = login(client, "pastor@example.org")
    assert client.post(f"{url}/submit", headers=pastor).status_code == 200
    assert client.post(f"{url}/submit", headers=pastor).status_code == 409
    zonal = login(client, "zonal@example.org")
    assert client.post(f"{url}/receive", headers=zonal).status_code == 200
    assert client.post(f"{url}/receive", headers=zonal).status_code == 409


def test_donors_and_categories_must_belong_to_the_church_and_zone(client, db_session, world):
    headers = login(client, "pastor@example.org")
    report = new_report(client, headers, world["church"], PERIOD).json()
    stranger = {
        "full_name": "Maria Perez",
        "document_id": "1010101",
        "amount": 500_000,
        "directory_id": str(uuid.uuid4()),
    }
    assert fill(client, headers, report, donors=[stranger]).status_code == 400
    db_session.rollback()  # each real request has its own session; the test shares one
    unknown = {"name": "Other", "amount": 1, "is_sent": False, "rubro_id": str(uuid.uuid4())}
    assert fill(client, headers, report, expenses=[unknown]).status_code == 400
