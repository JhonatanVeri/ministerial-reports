import pytest

from app.models import Role
from app.services.email import LogEmailSender, set_email_sender
from app.services.storage import MemoryStorage, set_storage
from tests.factories import (
    assign_pastor,
    assign_zonal,
    login,
    make_church,
    make_user,
    make_zone,
)
from tests.test_reports import create, fill

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200
PDF = b"%PDF-1.7\n" + b"0" * 200


@pytest.fixture()
def storage():
    backend = MemoryStorage()
    set_storage(backend)
    set_email_sender(LogEmailSender())
    yield backend
    set_storage(None)
    set_email_sender(None)


@pytest.fixture()
def report_ctx(client, db_session, storage):
    zone = make_zone(db_session)
    church = make_church(db_session, zone)
    pastor = make_user(db_session, "pastor@example.org")
    zonal = make_user(db_session, "zonal@example.org", Role.ZONAL)
    assign_pastor(db_session, pastor, church)
    assign_zonal(db_session, zonal, zone)
    pastor_headers = login(client, "pastor@example.org")
    report = fill(client, pastor_headers, create(client, pastor_headers, church))
    expense_id = report["document"]["expenses"][0]["id"]
    return {"report": report, "pastor": pastor_headers, "expense_id": expense_id}


def upload(client, ctx, data=JPEG, content_type="image/jpeg", name="receipt.jpg"):
    return client.post(
        f"/api/reports/{ctx['report']['id']}/attachments",
        headers=ctx["pastor"],
        data={"line_type": "expense", "line_id": ctx["expense_id"]},
        files={"file": (name, data, content_type)},
    )


def test_upload_and_download_receipt(client, report_ctx, storage):
    response = upload(client, report_ctx)
    assert response.status_code == 201, response.text
    assert len(storage.files) == 1
    link = client.get(
        f"/api/attachments/{response.json()['id']}/download", headers=report_ctx["pastor"]
    )
    assert link.status_code == 200 and link.json()["url"].startswith("memory://")


def test_pdf_is_accepted(client, report_ctx):
    assert upload(client, report_ctx, PDF, "application/pdf", "invoice.pdf").status_code == 201


def test_rejects_non_receipt_files_even_with_a_fake_type(client, report_ctx):
    fake = upload(client, report_ctx, b"MZ\x90\x00 not an image", "image/jpeg", "evil.jpg")
    assert fake.status_code == 415


def test_rejects_mismatched_declared_type(client, report_ctx):
    assert upload(client, report_ctx, PDF, "image/jpeg").status_code == 415


def test_rejects_files_over_the_limit(client, report_ctx, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(client, report_ctx).status_code == 413


def test_limit_of_files_per_item(client, report_ctx):
    for _ in range(5):
        assert upload(client, report_ctx).status_code == 201
    assert upload(client, report_ctx).status_code == 409


def test_deleting_removes_the_file_immediately_but_keeps_history(client, report_ctx, storage):
    attachment = upload(client, report_ctx).json()
    removed = client.delete(f"/api/attachments/{attachment['id']}", headers=report_ctx["pastor"])
    assert removed.status_code == 204
    assert storage.files == {}
    events = client.get(
        f"/api/reports/{report_ctx['report']['id']}/history", headers=report_ctx["pastor"]
    ).json()
    assert "attachment_deleted" in [e["event_type"] for e in events]


def test_removing_an_expense_line_purges_its_receipts(client, report_ctx, storage):
    upload(client, report_ctx)
    report = client.get(
        f"/api/reports/{report_ctx['report']['id']}", headers=report_ctx["pastor"]
    ).json()
    document = {**report["document"], "version": report["version"]}
    document["expenses"] = document["expenses"][1:]  # drop the line that has the receipt
    client.put(f"/api/reports/{report['id']}", headers=report_ctx["pastor"], json=document)
    assert storage.files == {}


def test_zonal_can_download_only_after_receiving(client, report_ctx):
    attachment = upload(client, report_ctx).json()
    zonal = login(client, "zonal@example.org")
    report_id = report_ctx["report"]["id"]
    client.post(f"/api/reports/{report_id}/submit", headers=report_ctx["pastor"])
    url = f"/api/attachments/{attachment['id']}/download"
    assert client.get(url, headers=zonal).status_code == 404
    client.post(f"/api/reports/{report_id}/receive", headers=zonal)
    assert client.get(url, headers=zonal).status_code == 200


def test_zonal_cannot_delete_pastors_receipts(client, report_ctx):
    attachment = upload(client, report_ctx).json()
    zonal = login(client, "zonal@example.org")
    report_id = report_ctx["report"]["id"]
    client.post(f"/api/reports/{report_id}/submit", headers=report_ctx["pastor"])
    client.post(f"/api/reports/{report_id}/receive", headers=zonal)
    assert client.delete(f"/api/attachments/{attachment['id']}", headers=zonal).status_code == 403


def test_receipt_changes_after_review_become_a_pending_update(client, report_ctx):
    attachment = upload(client, report_ctx).json()
    zonal = login(client, "zonal@example.org")
    report_id = report_ctx["report"]["id"]
    client.post(f"/api/reports/{report_id}/submit", headers=report_ctx["pastor"])
    client.post(f"/api/reports/{report_id}/receive", headers=zonal)
    client.delete(f"/api/attachments/{attachment['id']}", headers=report_ctx["pastor"])
    current = client.get(f"/api/reports/{report_id}", headers=report_ctx["pastor"]).json()
    assert current["status"] == "draft"


def test_zonal_can_pin_a_receipt(client, report_ctx):
    attachment = upload(client, report_ctx).json()
    zonal = login(client, "zonal@example.org")
    report_id = report_ctx["report"]["id"]
    client.post(f"/api/reports/{report_id}/submit", headers=report_ctx["pastor"])
    client.post(f"/api/reports/{report_id}/receive", headers=zonal)
    pinned = client.post(
        f"/api/attachments/{attachment['id']}/retain", headers=zonal, json={"retain": True}
    )
    assert pinned.json()["retain"] is True
