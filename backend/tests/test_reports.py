from datetime import date

import pytest

from app.models import AssignmentKind, Role
from app.models.common import today_local
from app.services.email import LogEmailSender, set_email_sender
from tests.factories import (
    assign_pastor,
    assign_zonal,
    login,
    make_church,
    make_user,
    make_zone,
)

PERIOD = today_local().replace(day=1)


@pytest.fixture()
def outbox():
    sender = LogEmailSender()
    set_email_sender(sender)
    yield sender.outbox
    set_email_sender(None)


@pytest.fixture()
def world(db_session, outbox):
    zone = make_zone(db_session)
    church = make_church(db_session, zone, "Iglesia Central")
    other = make_church(db_session, zone, "Iglesia Dos")
    pastor = make_user(db_session, "pastor@example.org")
    other_pastor = make_user(db_session, "pastor2@example.org")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_pastor(db_session, pastor, church)
    assign_pastor(db_session, other_pastor, other)
    assign_zonal(db_session, zonal, zone)
    return {"zone": zone, "church": church, "other": other}


def valid_document(version: int) -> dict:
    """A consistent report: donors match tithes and 'Varios' matches offerings."""
    return {
        "version": version,
        "active_members": 60,
        "inactive_members": 3,
        "previous_balance": 1_000_000,
        "various_offerings": 200_000,
        "services": [
            {
                "date": PERIOD.isoformat(),
                "adults": 70,
                "children": 20,
                "tithes": 600_000,
                "offerings": 200_000,
            }
        ],
        "donors": [
            {"full_name": "Maria Perez", "document_id": "1010101", "amount": 400_000},
            {"full_name": "Juan Gomez", "document_id": "2020202", "amount": 200_000},
        ],
        "expenses": [
            {"name": "Electricity", "amount": 80_000, "is_sent": False},
            {"name": "Social security", "amount": 100_000, "is_sent": True},
        ],
    }


def create(client, headers, church):
    response = client.post(
        "/api/reports",
        headers=headers,
        json={"church_id": str(church.id), "period": PERIOD.isoformat()},
    )
    assert response.status_code == 201, response.text
    return response.json()


def fill(client, headers, report):
    response = client.put(
        f"/api/reports/{report['id']}", headers=headers, json=valid_document(report["version"])
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_pastor_creates_report_with_deadline_and_no_duplicates(client, world):
    headers = login(client, "pastor@example.org")
    report = create(client, headers, world["church"])
    assert report["status"] == "draft"
    assert report["due_date"].endswith("-05")  # day five of the following month
    dup = client.post(
        "/api/reports",
        headers=headers,
        json={"church_id": str(world["church"].id), "period": PERIOD.isoformat()},
    )
    assert dup.status_code == 409


def test_pastor_cannot_create_report_for_another_church(client, world):
    headers = login(client, "pastor@example.org")
    response = client.post(
        "/api/reports",
        headers=headers,
        json={"church_id": str(world["other"].id), "period": PERIOD.isoformat()},
    )
    assert response.status_code == 403


def test_update_computes_summary(client, world):
    headers = login(client, "pastor@example.org")
    report = fill(client, headers, create(client, headers, world["church"]))
    summary = report["summary"]
    assert summary["total_entries"] == 800_000
    assert summary["district"] == 80_000  # 10 % of 800 000
    assert summary["finca"] == 8_000
    assert summary["total_expenses"] == 80_000 + 8_000 + 180_000
    assert summary["cash_balance"] == 1_000_000 + 800_000 - 268_000
    assert summary["is_consistent"] is True


def test_update_with_stale_version_is_rejected(client, world):
    headers = login(client, "pastor@example.org")
    report = create(client, headers, world["church"])
    fill(client, headers, report)
    stale = client.put(f"/api/reports/{report['id']}", headers=headers, json=valid_document(1))
    assert stale.status_code == 409
    assert stale.json()["detail"]["version"] == 2


def test_cannot_submit_when_donors_do_not_match(client, world):
    headers = login(client, "pastor@example.org")
    report = create(client, headers, world["church"])
    document = valid_document(report["version"])
    document["donors"][0]["amount"] = 100_000
    client.put(f"/api/reports/{report['id']}", headers=headers, json=document)
    response = client.post(f"/api/reports/{report['id']}/submit", headers=headers)
    assert response.status_code == 422
    assert response.json()["detail"]["tithes_match"] is False


def test_full_review_flow_with_notifications(client, world, outbox):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))

    sent = client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    assert sent.status_code == 200 and sent.json()["status"] == "submitted"
    assert [m.to for m in outbox] == ["zonal@example.org"]

    # Sent but not received: the zonal sees it in the list only, not the content.
    listing = client.get("/api/reports", headers=zonal).json()
    assert [i["status"] for i in listing] == ["submitted"]
    assert client.get(f"/api/reports/{report['id']}", headers=zonal).status_code == 404

    received = client.post(f"/api/reports/{report['id']}/receive", headers=zonal)
    assert received.status_code == 200
    assert received.json()["status"] == "received"
    assert received.json()["editable"] is False
    assert client.get(f"/api/reports/{report['id']}", headers=zonal).status_code == 200


def test_zonal_cannot_edit_a_report(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)
    response = client.put(
        f"/api/reports/{report['id']}", headers=zonal, json=valid_document(report["version"])
    )
    assert response.status_code == 403


def test_returned_report_is_editable_and_goes_back_to_submitted(client, world, outbox):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    returned = client.post(
        f"/api/reports/{report['id']}/return",
        headers=zonal,
        json={"text": "The electricity receipt is from the previous month"},
    )
    assert returned.status_code == 200
    assert "pastor@example.org" in [m.to for m in outbox]

    current = client.get(f"/api/reports/{report['id']}", headers=pastor).json()
    assert current["status"] == "returned" and current["editable"] is True
    observations = client.get(f"/api/reports/{report['id']}/observations", headers=pastor).json()
    assert observations[0]["text"].startswith("The electricity")

    again = client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    assert again.json()["status"] == "submitted"  # the zonal must receive it again


def test_editing_a_received_report_requires_sending_an_update(client, world, outbox):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)

    document = valid_document(2)
    document["expenses"][0]["amount"] = 90_000
    edited = client.put(f"/api/reports/{report['id']}", headers=pastor, json=document).json()
    assert edited["status"] == "draft"  # pending update, not yet visible to the zonal

    # The zonal still sees the last copy that was sent.
    seen = client.get(f"/api/reports/{report['id']}", headers=zonal).json()
    assert seen["pending_update"] is True
    assert seen["summary"]["total_expenses"] == 268_000

    outbox.clear()
    update = client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    assert update.json()["status"] == "received"  # no second manual receive needed
    assert "Informe actualizado" in outbox[0].subject
    seen = client.get(f"/api/reports/{report['id']}", headers=zonal).json()
    assert seen["summary"]["total_expenses"] == 278_000


def test_edits_to_a_not_yet_received_report_show_up_directly(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    document = valid_document(2)
    document["expenses"][0]["amount"] = 95_000
    client.put(f"/api/reports/{report['id']}", headers=pastor, json=document)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)
    seen = client.get(f"/api/reports/{report['id']}", headers=zonal).json()
    assert seen["summary"]["total_expenses"] == 283_000


def test_zonal_acting_as_caretaker_reviews_himself(client, db_session, world):
    # The zonal pastor takes over a vacant church and files its report.
    vacant = make_church(db_session, world["zone"], "Iglesia Vacante")
    zonal_user = make_user(db_session, "zonal2@example.org", Role.ZONAL)
    assign_zonal(db_session, zonal_user, world["zone"])
    assign_pastor(db_session, zonal_user, vacant, AssignmentKind.CARETAKER)
    headers = login(client, "zonal2@example.org")
    report = fill(client, headers, create(client, headers, vacant))
    client.post(f"/api/reports/{report['id']}/submit", headers=headers)
    received = client.post(f"/api/reports/{report['id']}/receive", headers=headers).json()
    assert received["self_reviewed"] is True


def test_history_records_every_step(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)
    events = client.get(f"/api/reports/{report['id']}/history", headers=zonal).json()
    assert [e["event_type"] for e in events] == ["created", "updated", "submitted", "received"]


def test_zonal_cannot_see_other_zones_reports(client, db_session, world):
    foreign_zone = make_zone(db_session, "Zona Norte")
    foreign_church = make_church(db_session, foreign_zone, "Iglesia Norte")
    foreign_pastor = make_user(db_session, "norte@example.org")
    assign_pastor(db_session, foreign_pastor, foreign_church)
    foreign = login(client, "norte@example.org")
    report = fill(client, foreign, create(client, foreign, foreign_church))
    client.post(f"/api/reports/{report['id']}/submit", headers=foreign)
    zonal = login(client, "zonal@example.org")
    assert client.post(f"/api/reports/{report['id']}/receive", headers=zonal).status_code == 404
    assert client.get("/api/reports", headers=zonal).json() == []


def test_new_pastor_does_not_see_earlier_reports_until_approved(client, db_session, world):
    old = login(client, "pastor@example.org")
    first = date(PERIOD.year - 1, PERIOD.month, 1)
    old_report = client.post(
        "/api/reports",
        headers=old,
        json={"church_id": str(world["church"].id), "period": first.isoformat()},
    )
    assert old_report.status_code == 201
    old_id = old_report.json()["id"]

    # A new titular replaces the previous pastor this month.
    newcomer = make_user(db_session, "nuevo@example.org")
    zonal = login(client, "zonal@example.org")
    client.post(
        f"/api/churches/{world['church'].id}/assignments",
        headers=zonal,
        json={"user_id": str(newcomer.id), "kind": "titular", "start_date": PERIOD.isoformat()},
    )
    new = login(client, "nuevo@example.org")
    assert client.get(f"/api/reports/{old_id}", headers=new).status_code == 404

    request = client.post(
        "/api/access-requests",
        headers=new,
        json={"church_id": str(world["church"].id), "period": first.isoformat()},
    )
    assert request.status_code == 201
    still = client.get(f"/api/reports/{old_id}", headers=new)
    assert still.status_code == 404  # pending is not approved

    decision = client.post(
        f"/api/access-requests/{request.json()['id']}/decision",
        headers=zonal,
        json={"approve": True},
    )
    assert decision.status_code == 200
    assert client.get(f"/api/reports/{old_id}", headers=new).status_code == 200


def test_overview_and_consolidated_for_the_zonal(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)

    overview = client.get(
        f"/api/zones/{world['zone'].id}/overview",
        headers=zonal,
        params={"period": PERIOD.isoformat()},
    ).json()
    states = {i["church_name"]: i["status"] for i in overview}
    assert states == {"Iglesia Central": "received", "Iglesia Dos": "missing"}

    totals = client.get(
        f"/api/zones/{world['zone'].id}/consolidated",
        headers=zonal,
        params={"period": PERIOD.isoformat()},
    ).json()
    assert totals["counts"]["received"] == 1 and totals["counts"]["missing"] == 1
    assert totals["totals"]["total_entries"] == 800_000
    assert totals["totals"]["district"] == 80_000


def test_new_pastor_copying_previous_report_gets_names_without_amounts(client, db_session, world):
    old = login(client, "pastor@example.org")
    previous_period = (
        date(PERIOD.year - 1, 12, 1)
        if PERIOD.month == 1
        else PERIOD.replace(month=PERIOD.month - 1)
    )
    created = client.post(
        "/api/reports",
        headers=old,
        json={"church_id": str(world["church"].id), "period": previous_period.isoformat()},
    ).json()
    document = valid_document(created["version"])
    document["services"][0]["date"] = previous_period.isoformat()
    client.put(f"/api/reports/{created['id']}", headers=old, json=document)

    newcomer = make_user(db_session, "nuevo@example.org")
    zonal = login(client, "zonal@example.org")
    client.post(
        f"/api/churches/{world['church'].id}/assignments",
        headers=zonal,
        json={"user_id": str(newcomer.id), "kind": "titular", "start_date": PERIOD.isoformat()},
    )
    new = login(client, "nuevo@example.org")
    copied = client.post(
        "/api/reports",
        headers=new,
        json={
            "church_id": str(world["church"].id),
            "period": PERIOD.isoformat(),
            "copy_from_previous": True,
        },
    ).json()
    assert [e["name"] for e in copied["document"]["expenses"]] == ["Electricity", "Social security"]
    assert all(e["amount"] == 0 for e in copied["document"]["expenses"])
    assert copied["document"]["donors"] == []


def test_new_pastor_cannot_create_a_report_for_a_month_before_arrival(client, db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "late@example.org")
    assign_pastor(db_session, pastor, church, start=date(2026, 12, 1))
    headers = login(client, "late@example.org")
    response = client.post(
        "/api/reports",
        json={"church_id": str(church.id), "period": "2026-11-01"},
        headers=headers,
    )
    assert response.status_code == 403
    assert "before your arrival" in response.json()["detail"]


def test_only_a_report_never_sent_can_be_deleted_by_its_pastor(client, db_session, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    other = login(client, "pastor2@example.org")
    draft = create(client, pastor, world["church"])
    fill(client, pastor, draft)

    assert client.delete(f"/api/reports/{draft['id']}", headers=other).status_code in (403, 404)
    assert client.delete(f"/api/reports/{draft['id']}", headers=zonal).status_code in (403, 404)
    gone = client.delete(f"/api/reports/{draft['id']}", headers=pastor)
    assert gone.status_code == 204
    assert client.get(f"/api/reports/{draft['id']}", headers=pastor).status_code == 404
    assert client.get("/api/reports", headers=pastor).json() == []
    # the month is free again, and the deletion is in the zone's activity
    again = create(client, pastor, world["church"])
    assert again["id"] != draft["id"]
    log = client.get("/api/activity", headers=zonal).json()
    assert any(entry["action"] == "report_deleted" for entry in log)

    sent = fill(client, pastor, again)
    assert client.post(f"/api/reports/{sent['id']}/submit", headers=pastor).status_code == 200
    assert client.delete(f"/api/reports/{sent['id']}", headers=pastor).status_code in (403, 409)
    assert client.get(f"/api/reports/{sent['id']}", headers=pastor).status_code == 200
