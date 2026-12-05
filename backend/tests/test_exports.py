import io

from openpyxl import load_workbook

from app.models import Role
from tests.factories import assign_pastor, assign_zonal, login, make_church, make_user, make_zone
from tests.test_reports import create, fill


def _ready(client, db_session):
    zone = make_zone(db_session)
    church = make_church(db_session, zone, "Iglesia La Laguna")
    pastor = make_user(db_session, "pastor@example.org")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_pastor(db_session, pastor, church)
    assign_zonal(db_session, zonal, zone)
    headers = login(client, "pastor@example.org")
    return fill(client, headers, create(client, headers, church)), headers


def test_excel_export_has_the_three_sheets_and_the_numbers(client, db_session):
    report, headers = _ready(client, db_session)
    response = client.get(
        f"/api/reports/{report['id']}/export", params={"format": "xlsx"}, headers=headers
    )
    assert response.status_code == 200
    assert "reporte-iglesia-la-laguna-" in response.headers["content-disposition"]
    workbook = load_workbook(io.BytesIO(response.content))
    assert workbook.sheetnames == ["Reporte", "Dineros a enviar", "Donaciones"]
    values = {c.value for row in workbook["Reporte"].iter_rows() for c in row}
    assert 800_000 in values  # total entries
    assert "Balance en caja" in values
    sent = {c.value for row in workbook["Dineros a enviar"].iter_rows() for c in row}
    assert 80_000 in sent  # 10 % to the district


def test_pdf_export_is_a_pdf(client, db_session):
    report, headers = _ready(client, db_session)
    response = client.get(
        f"/api/reports/{report['id']}/export", params={"format": "pdf"}, headers=headers
    )
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")


def test_export_follows_visibility_rules(client, db_session):
    report, headers = _ready(client, db_session)
    zonal = login(client, "zonal@example.org")
    url = f"/api/reports/{report['id']}/export"
    assert client.get(url, params={"format": "pdf"}, headers=zonal).status_code == 404
    client.post(f"/api/reports/{report['id']}/submit", headers=headers)
    client.post(f"/api/reports/{report['id']}/receive", headers=zonal)
    assert client.get(url, params={"format": "pdf"}, headers=zonal).status_code == 200


def test_unknown_format_is_rejected(client, db_session):
    report, headers = _ready(client, db_session)
    response = client.get(
        f"/api/reports/{report['id']}/export", params={"format": "doc"}, headers=headers
    )
    assert response.status_code == 422
