"""Regression tests for the first phase of the forensic audit."""

from datetime import date

import pytest

from app.core.security import create_invitation_token
from app.models import AssignmentKind, PastorAssignment, Role, Rubro, RubroKind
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

NEW = "Brand-new-pass1"


@pytest.fixture()
def outbox():
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender.outbox
    set_email_sender(None)


def test_links_die_when_the_email_is_corrected(client, db_session, outbox):
    user = make_user(db_session, "wrong@example.org", password=None)
    invitation = create_invitation_token(user.id, user.email)
    user.email = "right@example.org"
    db_session.commit()
    body = {"token": invitation, "new_password": NEW}
    assert client.post("/api/auth/invitation/accept", json=body).status_code == 400

    user = make_user(db_session, "old@example.org", password=PASSWORD)
    client.post("/api/auth/forgot-password", json={"email": "old@example.org"})
    reset = outbox[-1].body.split("token=")[1].split()[0]
    user.email = "new@example.org"
    db_session.commit()
    body = {"token": reset, "new_password": NEW}
    assert client.post("/api/auth/reset-password", json=body).status_code == 400


def test_zonal_cannot_take_on_a_pastor_of_another_zone(client, db_session):
    mine, foreign = make_zone(db_session), make_zone(db_session, "Zona Norte")
    my_church = make_church(db_session, mine)
    their_church = make_church(db_session, foreign, "Iglesia Norte")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_zonal(db_session, zonal, mine)
    pastor = make_user(db_session, "theirs@example.org")
    assign_pastor(db_session, pastor, their_church)
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/churches/{my_church.id}/assignments",
        json={"user_id": str(pastor.id), "kind": "caretaker", "start_date": "2026-01-01"},
        headers=headers,
    )
    assert response.status_code == 403

    # even if an administrator made them caretaker here, the account stays with its own zone
    assign_pastor(db_session, pastor, my_church, kind=AssignmentKind.CARETAKER)
    response = client.post(f"/api/users/{pastor.id}/deactivate", headers=headers)
    assert response.status_code == 404


def test_returning_pastor_does_not_see_the_months_in_between(client, db_session):
    church = make_church(db_session, make_zone(db_session))
    first = make_user(db_session, "first@example.org")
    interim = make_user(db_session, "interim@example.org")
    for user, start, end in [
        (first, date(2026, 1, 1), date(2026, 3, 31)),
        (interim, date(2026, 4, 1), date(2026, 5, 31)),
        (first, date(2026, 6, 1), None),
    ]:
        db_session.add(
            PastorAssignment(
                user_id=user.id,
                church_id=church.id,
                kind=AssignmentKind.TITULAR,
                start_date=start,
                end_date=end,
            )
        )
    db_session.commit()
    headers = login(client, "first@example.org")

    def create(period):
        body = {"church_id": str(church.id), "period": period}
        return client.post("/api/reports", json=body, headers=headers).status_code

    assert create("2026-04-01") == 403
    assert create("2026-02-01") == 201
    assert create("2026-06-01") == 201


def test_zone_rubro_line_cannot_be_dropped_or_kept_back(client, db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "pastor@example.org")
    assign_pastor(db_session, pastor, church)
    rubro = Rubro(
        zone_id=zone.id,
        name="Fondo de zona",
        kind=RubroKind.FREE_AMOUNT,
        is_sent=True,
        applies_to_all=True,
        first_period=date(2026, 1, 1),
    )
    db_session.add(rubro)
    db_session.commit()
    headers = login(client, "pastor@example.org")
    report = client.post(
        "/api/reports",
        json={"church_id": str(church.id), "period": "2026-05-01"},
        headers=headers,
    ).json()
    assert report["required_rubro_ids"] == [str(rubro.id)]

    document = report["document"]
    document["expenses"][0].update(name="Otra cosa", is_sent=False, amount=5000)
    url = f"/api/reports/{report['id']}"
    saved = client.put(url, json={**document, "version": report["version"]}, headers=headers)
    assert saved.status_code == 200, saved.text
    line = saved.json()["document"]["expenses"][0]
    assert (line["name"], line["is_sent"], line["amount"]) == ("Fondo de zona", True, 5000)

    document = {**saved.json()["document"], "expenses": []}
    body = {**document, "version": saved.json()["version"]}
    assert client.put(url, json=body, headers=headers).status_code == 422
