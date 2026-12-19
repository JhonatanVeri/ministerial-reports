# ruff: noqa: F811, F401
import io

from openpyxl import load_workbook

from tests.test_reports import PERIOD, create, fill, login, outbox, world  # noqa: F401


def _received(client, world):
    pastor = login(client, "pastor@example.org")
    zonal = login(client, "zonal@example.org")
    report = fill(client, pastor, create(client, pastor, world["church"]))
    client.post(f"/api/reports/{report['id']}/submit", headers=pastor)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)
    return pastor, zonal


def _analytics(client, world, zonal, **params):
    params = {"start": PERIOD.isoformat(), "end": PERIOD.isoformat(), **params}
    return client.get(f"/api/zones/{world['zone'].id}/analytics", headers=zonal, params=params)


def test_analytics_matches_the_consolidated_view(client, world):
    _, zonal = _received(client, world)
    consolidated = client.get(
        f"/api/zones/{world['zone'].id}/consolidated",
        headers=zonal,
        params={"period": PERIOD.isoformat()},
    ).json()
    data = _analytics(client, world, zonal).json()
    month = data["series"][0]
    assert month["total_entries"] == consolidated["totals"]["total_entries"] > 0
    assert month["counts"] == {
        "expected": 2, "delivered": 1, "received": 1, "late": month["counts"]["late"],
        "late_delivered": month["counts"]["late_delivered"],
    }  # fmt: skip
    assert data["kpis"]["total_entries_total"] == month["total_entries"]
    central = next(c for c in data["churches"] if c["church_name"] == "Iglesia Central")
    assert central["reports_received"] == 1 and central["total_entries"] == month["total_entries"]
    other = next(c for c in data["churches"] if c["church_name"] == "Iglesia Dos")
    assert other["reports_delivered"] == 0 and other["total_entries"] == 0


def test_analytics_never_exposes_donor_identities(client, world):
    _, zonal = _received(client, world)
    text = _analytics(client, world, zonal).text
    assert "1090123456" not in text and "Juan Perez" not in text
    assert _analytics(client, world, zonal).json()["series"][0]["donors"] >= 1


def test_expenses_are_grouped_by_rubro_with_their_share(client, world):
    _, zonal = _received(client, world)
    rubros = _analytics(client, world, zonal).json()["expenses_by_rubro"]
    assert rubros and rubros[0]["amount"] >= rubros[-1]["amount"]
    assert 0 < sum(r["share_bp"] for r in rubros) <= 10000


def test_range_is_validated_and_limited_to_the_zone_manager(client, world):
    pastor, zonal = _received(client, world)
    assert _analytics(client, world, zonal, start="2027-01-01", end="2026-01-01").status_code == 422
    assert _analytics(client, world, zonal, start="2020-01-01", end="2026-01-01").status_code == 422
    assert _analytics(client, world, pastor).status_code == 403
    assert client.get(f"/api/zones/{world['zone'].id}/analytics", headers=zonal).status_code == 200


def test_consolidated_export_as_excel_and_pdf(client, world):
    _, zonal = _received(client, world)
    url = f"/api/zones/{world['zone'].id}/consolidated/export"
    xlsx = client.get(url, headers=zonal, params={"period": PERIOD.isoformat(), "format": "xlsx"})
    assert xlsx.status_code == 200 and "consolidado-zona-sur" in xlsx.headers["content-disposition"]
    sheet = load_workbook(io.BytesIO(xlsx.content)).active
    values = [c.value for row in sheet.iter_rows() for c in row if c.value is not None]
    assert "Iglesia Central" in values and "TOTAL ZONA" in values and "Iglesia Dos" in values
    pdf = client.get(url, headers=zonal, params={"period": PERIOD.isoformat(), "format": "pdf"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_consolidated_export_is_for_the_zonal_only(client, world):
    pastor, _ = _received(client, world)
    url = f"/api/zones/{world['zone'].id}/consolidated/export"
    denied = client.get(url, headers=pastor, params={"period": PERIOD.isoformat(), "format": "pdf"})
    assert denied.status_code == 403
