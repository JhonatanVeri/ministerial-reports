from datetime import date

from app.models import ParamKey, Role
from app.services.email import LogEmailSender, set_email_sender
from app.services.exports import build_xlsx
from app.services.parameters import resolve_parameter, set_parameter
from tests.factories import make_church, make_user, make_zone


def test_password_recovery_is_limited_and_does_not_reveal_accounts(client, db_session):
    make_user(db_session, "a@example.org")
    sender = LogEmailSender()
    set_email_sender(sender)
    answers = {
        client.post("/api/auth/forgot-password", json={"email": "a@example.org"}).status_code
        for _ in range(8)
    }
    assert answers == {202}
    assert len(sender.outbox) == 3


def test_typed_text_never_becomes_a_formula():
    import io

    from openpyxl import load_workbook

    document = {
        "pastor_name": "=1+1",
        "place": "",
        "services": [],
        "donors": [{"full_name": "=HYPERLINK(1)", "document_id": "123", "amount": 0}],
        "expenses": [],
        "averages": {},
        "special_sunday_offering": 0,
        "previous_balance": 0,
        "various_offerings": 0,
        "active_members": 0,
        "inactive_members": 0,
    }
    for key in (
        "converts reinstated integrated transferred retired baptized_water baptized_spirit "
        "divine_healing lay_members deaths adherents"
    ).split():
        document[key] = 0
    summary = dict.fromkeys(
        "tithes offerings district finca total_entries total_expenses cash_balance "
        "total_to_send donors_total members_total".split(),
        0,
    ) | {"percent_lines": [], "to_send": []}
    book = load_workbook(io.BytesIO(build_xlsx("Central", date(2026, 1, 1), document, summary)))
    assert not [c for ws in book for row in ws.iter_rows() for c in row if c.data_type == "f"]


def test_a_new_value_keeps_the_change_scheduled_after_it(db_session):
    church = make_church(db_session, make_zone(db_session))
    key = ParamKey.DEADLINE_DAY
    set_parameter(db_session, church.zone_id, key, 20, 0, date(2030, 6, 1))
    set_parameter(db_session, church.zone_id, key, 10, 0, date(2030, 1, 1))
    assert resolve_parameter(db_session, church, key, date(2030, 3, 1))[0] == 10
    assert resolve_parameter(db_session, church, key, date(2030, 7, 1))[0] == 20


def test_amounts_that_do_not_fit_are_rejected_not_crashed(client, db_session):
    from tests.factories import assign_pastor, login

    church = make_church(db_session, make_zone(db_session))
    pastor = make_user(db_session, "p@example.org", Role.PASTOR)
    assign_pastor(db_session, pastor, church)
    auth = login(client, "p@example.org")
    body = {"months": [{"period": "2025-01-01", "tithes": 3_000_000_000}]}
    response = client.put(f"/api/churches/{church.id}/historical", json=body, headers=auth)
    assert response.status_code == 422
