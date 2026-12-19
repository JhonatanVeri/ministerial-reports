# ruff: noqa: F811, F401
from tests.test_reports import PERIOD, create, fill, login, outbox, world  # noqa: F401
from tests.test_zone_analytics import _analytics


def _past(months_back: int) -> str:
    index = PERIOD.year * 12 + PERIOD.month - 1 - months_back
    return f"{index // 12}-{index % 12 + 1:02d}-01"


def _put(client, world, headers, months):
    return client.put(
        f"/api/churches/{world['church'].id}/historical", headers=headers, json={"months": months}
    )


def test_pastor_loads_past_months_and_the_zonal_reads_them(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    months = [
        {"period": _past(2), "tithes": 4000000, "offerings": 900000, "total_expenses": 3000000},
        {"period": _past(1), "tithes": 4500000, "offerings": 1000000, "total_expenses": 3100000},
    ]
    saved = _put(client, world, pastor, months)
    assert saved.status_code == 200
    assert [m["total_entries"] for m in saved.json()] == [4900000, 5500000]
    again = _put(client, world, pastor, [{**months[0], "tithes": 4100000}])  # update, not duplicate
    assert again.json()[0]["tithes"] == 4100000
    listing = client.get(f"/api/churches/{world['church'].id}/historical", headers=zonal)
    assert listing.status_code == 200 and len(listing.json()) == 2
    assert listing.json()[0]["period"] == _past(1)  # newest first


def test_only_past_months_without_a_report_are_accepted(client, world):
    pastor = login(client, "pastor@example.org")
    assert _put(client, world, pastor, [{"period": PERIOD.isoformat()}]).status_code == 422
    twice = [{"period": _past(1)}, {"period": _past(1)}]
    assert _put(client, world, pastor, twice).status_code == 422
    # a month that already has a full report cannot also have a historical total
    create(client, pastor, world["church"])
    assert _put(client, world, pastor, [{"period": PERIOD.isoformat()}]).status_code == 422


def test_only_the_assigned_pastor_edits_and_nothing_is_saved_when_one_month_fails(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    assert _put(client, world, zonal, [{"period": _past(1)}]).status_code == 403
    bad = [{"period": _past(2), "tithes": 1}, {"period": PERIOD.isoformat()}]
    assert _put(client, world, pastor, bad).status_code == 422
    assert client.get(f"/api/churches/{world['church'].id}/historical", headers=pastor).json() == []
    assert (
        client.delete(
            f"/api/churches/{world['church'].id}/historical/{_past(2)}", headers=pastor
        ).status_code
        == 404
    )


def test_analytics_includes_historical_money_without_counting_it_as_a_report(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    _put(
        client,
        world,
        pastor,
        [{"period": _past(1), "tithes": 4000000, "offerings": 1000000, "total_expenses": 2500000}],
    )
    data = _analytics(client, world, zonal, start=_past(1), end=_past(1)).json()
    month = data["series"][0]
    assert month["total_entries"] == 5000000 and month["total_expenses"] == 2500000
    assert month["counts"]["historical"] == 1 and month["counts"]["received"] == 0
    church = next(c for c in data["churches"] if c["church_name"] == "Iglesia Central")
    assert church["historical_months"] == 1 and church["avg_monthly_entries"] == 5000000
    assert church["reports_received"] == 0 and church["tithe_per_member"] is None
