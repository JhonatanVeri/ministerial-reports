import uuid
from datetime import date

import pytest

from app.models import ParamKey, Role
from app.services.parameters import (
    applicable_rubros,
    deadline_for,
    resolve_parameter,
    set_parameter,
)
from tests.factories import assign_pastor, assign_zonal, login, make_church, make_user, make_zone


@pytest.fixture()
def setup(db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    other = make_church(db_session, zone, "Iglesia Dos")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_zonal(db_session, zonal, zone)
    return zone, church, other


def test_defaults_apply_when_nothing_is_configured(db_session, setup):
    _, church, _ = setup
    assert resolve_parameter(db_session, church, ParamKey.DISTRICT_PCT, date(2026, 10, 1)) == (
        1000,
        1000,
    )


def test_changing_a_percentage_keeps_history(db_session, setup):
    zone, church, _ = setup
    set_parameter(db_session, zone.id, ParamKey.DISTRICT_PCT, 700, 1000, date(2026, 1, 1))
    set_parameter(db_session, zone.id, ParamKey.DISTRICT_PCT, 1000, 1000, date(2026, 3, 1))
    feb = resolve_parameter(db_session, church, ParamKey.DISTRICT_PCT, date(2026, 2, 15))
    mar = resolve_parameter(db_session, church, ParamKey.DISTRICT_PCT, date(2026, 3, 1))
    assert feb == (700, 1000)  # February keeps the 7 % that was in force
    assert mar == (1000, 1000)


def test_church_override_wins_over_zone_value(db_session, setup):
    zone, church, other = setup
    set_parameter(db_session, zone.id, ParamKey.DISTRICT_PCT, 1000, 1000, date(2026, 1, 1))
    set_parameter(
        db_session, zone.id, ParamKey.DISTRICT_PCT, 500, 0, date(2026, 1, 1), church_id=church.id
    )
    on = date(2026, 5, 1)
    assert resolve_parameter(db_session, church, ParamKey.DISTRICT_PCT, on) == (500, 0)
    assert resolve_parameter(db_session, other, ParamKey.DISTRICT_PCT, on) == (1000, 1000)


def test_deadline_is_day_five_of_the_following_month(db_session, setup):
    _, church, _ = setup
    assert deadline_for(db_session, church, date(2026, 11, 1)) == date(2026, 12, 5)
    assert deadline_for(db_session, church, date(2026, 12, 1)) == date(2027, 1, 5)


def test_zonal_can_change_the_deadline_day(client, db_session, setup):
    zone, church, _ = setup
    headers = login(client, "zonal@example.org")
    response = client.put(
        f"/api/zones/{zone.id}/parameters",
        headers=headers,
        json={"key": "deadline_day", "value": 10, "valid_from": "2026-01-01"},
    )
    assert response.status_code == 200
    assert deadline_for(db_session, church, date(2026, 11, 1)) == date(2026, 12, 10)


def test_invalid_percentage_is_rejected(client, setup):
    zone, _, _ = setup
    headers = login(client, "zonal@example.org")
    response = client.put(
        f"/api/zones/{zone.id}/parameters",
        headers=headers,
        json={"key": "district_pct", "value": 20_000, "valid_from": "2026-01-01"},
    )
    assert response.status_code == 422


def test_pastor_cannot_change_parameters(client, db_session, setup):
    zone, _, _ = setup
    make_user(db_session, "pastor@example.org")
    headers = login(client, "pastor@example.org")
    response = client.put(
        f"/api/zones/{zone.id}/parameters",
        headers=headers,
        json={"key": "deadline_day", "value": 9, "valid_from": "2026-01-01"},
    )
    assert response.status_code == 403


def test_rubro_for_n_months_for_some_churches(client, db_session, setup):
    zone, church, other = setup
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/zones/{zone.id}/rubros",
        headers=headers,
        json={
            "name": "Venezuela earthquake offering",
            "kind": "free_amount",
            "applies_to_all": False,
            "church_ids": [str(church.id)],
            "first_period": "2026-11-17",
            "duration_months": 2,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["first_period"] == "2026-11-01"
    assert body["last_period"] == "2026-12-01"
    assert [r.name for r in applicable_rubros(db_session, church, date(2026, 12, 1))] == [
        "Venezuela earthquake offering"
    ]
    assert applicable_rubros(db_session, church, date(2027, 1, 1)) == []
    assert applicable_rubros(db_session, other, date(2026, 12, 1)) == []


def test_permanent_percent_rubro_applies_to_every_church(client, db_session, setup):
    zone, church, other = setup
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/zones/{zone.id}/rubros",
        headers=headers,
        json={
            "name": "Zonal fund",
            "kind": "percent",
            "value_bp": 200,
            "first_period": "2026-01-01",
        },
    )
    assert response.status_code == 201
    for target in (church, other):
        assert len(applicable_rubros(db_session, target, date(2030, 6, 1))) == 1


def test_percent_rubro_requires_a_value(client, setup):
    zone, _, _ = setup
    headers = login(client, "zonal@example.org")
    response = client.post(
        f"/api/zones/{zone.id}/rubros",
        headers=headers,
        json={"name": "Broken", "kind": "percent", "value_bp": 0},
    )
    assert response.status_code == 422


def test_rubros_can_be_edited_and_reopened(client, db_session, setup):
    zone, church, other = setup
    headers = login(client, "zonal@example.org")
    created = client.post(
        f"/api/zones/{zone.id}/rubros",
        headers=headers,
        json={"name": "Sociales", "kind": "percent", "value_bp": 100, "first_period": "2026-11-01"},
    ).json()
    edit = {
        "name": "Fondo social",
        "value_bp": 250,
        "round_to": 100,
        "is_sent": False,
        "applies_to_all": False,
        "church_ids": [str(church.id)],
    }
    ok = client.patch(f"/api/rubros/{created['id']}", headers=headers, json=edit)
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["name"] == "Fondo social" and body["value_bp"] == 250 and body["is_sent"] is False
    assert body["church_ids"] == [str(church.id)] and body["kind"] == "percent"
    assert [r.name for r in applicable_rubros(db_session, church, date(2026, 12, 1))] == [
        "Fondo social"
    ]
    assert applicable_rubros(db_session, other, date(2026, 12, 1)) == []

    zero = client.patch(
        f"/api/rubros/{created['id']}", headers=headers, json=edit | {"value_bp": 0}
    )
    assert zero.status_code == 422
    nobody = client.patch(
        f"/api/rubros/{created['id']}",
        headers=headers,
        json=edit | {"church_ids": [], "applies_to_all": False},
    )
    assert nobody.status_code == 422
    foreign = client.patch(
        f"/api/rubros/{created['id']}",
        headers=headers,
        json=edit | {"church_ids": [str(uuid.uuid4())]},
    )
    assert foreign.status_code == 400

    assert client.post(f"/api/rubros/{created['id']}/reopen", headers=headers).status_code == 409
    client.post(f"/api/rubros/{created['id']}/end", headers=headers)
    ended = client.get(f"/api/zones/{zone.id}/rubros", headers=headers).json()[0]
    assert ended["last_period"] is not None
    reopened = client.post(f"/api/rubros/{created['id']}/reopen", headers=headers)
    assert reopened.status_code == 200 and reopened.json()["last_period"] is None
    assert applicable_rubros(db_session, church, date(2030, 1, 1)) != []


def test_only_the_zonal_of_the_zone_edits_its_rubros(client, db_session, setup):
    zone, church, other = setup
    headers = login(client, "zonal@example.org")
    created = client.post(
        f"/api/zones/{zone.id}/rubros",
        headers=headers,
        json={"name": "Sociales", "kind": "free_amount"},
    ).json()
    pastor = make_user(db_session, "pastor@example.org")
    assign_pastor(db_session, pastor, church)
    mine = login(client, "pastor@example.org")
    body = {"name": "Otro nombre"}
    assert client.patch(f"/api/rubros/{created['id']}", headers=mine, json=body).status_code == 403
    assert client.post(f"/api/rubros/{created['id']}/reopen", headers=mine).status_code == 403
