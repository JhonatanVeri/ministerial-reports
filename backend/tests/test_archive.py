# ruff: noqa: F811, F401  (pytest fixtures imported from test_attachments)
import httpx

from app.models import Attachment
from app.services import archiver
from app.services.drive import DriveFile, GoogleDriveArchive, set_archive
from tests.factories import login
from tests.test_attachments import report_ctx, storage, upload  # noqa: F401 - fixtures


class FakeArchive:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def read(self, file_id):
        return b"archived bytes"

    def delete(self, file_id):
        self.deleted = file_id

    def upload(self, path, name, content_type, data):
        if self.fail:
            raise RuntimeError("drive down")
        self.calls.append((path, name, data))
        return DriveFile("drive-1", "https://drive.example/file/drive-1")


def _receipt(client, db_session, report_ctx, storage):
    upload(client, report_ctx)
    return db_session.query(Attachment).one(), storage, report_ctx["pastor"]


def test_old_receipts_are_copied_to_drive_and_removed_from_storage(
    client, db_session, monkeypatch, report_ctx, storage
):
    attachment, _, headers = _receipt(client, db_session, report_ctx, storage)
    monkeypatch.setattr(archiver.get_settings(), "archive_after_days", -1)
    fake = FakeArchive()
    set_archive(fake)
    result = archiver.archive_stale_receipts(db_session)
    set_archive(None)
    assert result == {"archived": 1, "failed": 0, "skipped": 0}
    assert fake.calls[0][0][0] == "Iglesia Central"
    db_session.refresh(attachment)
    assert attachment.archived_at and attachment.drive_file_id == "drive-1"
    assert attachment.storage_key not in storage.files
    link = client.get(f"/api/attachments/{attachment.id}/download", headers=headers).json()
    assert link["archived"] is True and link["url"].endswith("/content")
    set_archive(fake)
    assert client.get(link["url"], headers=headers).content == b"archived bytes"
    assert client.delete(f"/api/attachments/{attachment.id}", headers=headers).status_code == 204
    set_archive(None)
    assert fake.deleted == "drive-1"


def test_failed_upload_keeps_the_receipt_where_it_is(
    client, db_session, monkeypatch, report_ctx, storage
):
    attachment, _, _ = _receipt(client, db_session, report_ctx, storage)
    monkeypatch.setattr(archiver.get_settings(), "archive_after_days", -1)
    set_archive(FakeArchive(fail=True))
    result = archiver.archive_stale_receipts(db_session)
    set_archive(None)
    assert result["failed"] == 1 and result["archived"] == 0
    db_session.refresh(attachment)
    assert attachment.archived_at is None and attachment.storage_key in storage.files


def test_pinned_receipts_are_not_archived(client, db_session, monkeypatch, report_ctx, storage):
    attachment, _, _ = _receipt(client, db_session, report_ctx, storage)
    attachment.retain = True
    db_session.commit()
    monkeypatch.setattr(archiver.get_settings(), "archive_after_days", -1)
    set_archive(FakeArchive())
    assert archiver.archive_stale_receipts(db_session)["archived"] == 0
    set_archive(None)


def test_zone_without_drive_is_skipped(client, db_session, monkeypatch, report_ctx, storage):
    attachment, _, _ = _receipt(client, db_session, report_ctx, storage)
    monkeypatch.setattr(archiver.get_settings(), "archive_after_days", -1)
    set_archive(None)
    assert archiver.archive_stale_receipts(db_session) == {
        "archived": 0,
        "failed": 0,
        "skipped": 1,
    }
    db_session.refresh(attachment)
    assert attachment.archived_at is None


def test_zone_drive_credentials_are_stored_encrypted_and_used(
    client, db_session, monkeypatch, report_ctx, storage
):
    from app.models import Role, Zone
    from app.services import drive
    from tests.factories import make_user

    make_user(db_session, "admin@example.org", Role.ADMIN)
    admin = login(client, "admin@example.org")
    zonal = login(client, "zonal@example.org")
    zone = db_session.query(Zone).one()
    response = client.put(
        f"/api/zones/{zone.id}/drive",
        json={"refresh_token": "1//refresh-token-value", "folder_id": "folder-123"},
        headers=admin,
    )
    assert response.status_code == 200 and response.json() == {
        "configured": True,
        "folder_id": "folder-123",
    }
    db_session.refresh(zone)
    assert zone.drive_refresh_token.startswith("enc1:")
    assert "refresh-token-value" not in zone.drive_refresh_token
    status = client.get(f"/api/zones/{zone.id}/drive", headers=zonal).json()
    assert status == {"configured": True, "folder_id": "folder-123"}
    assert "refresh_token" not in status

    archive = drive.get_archive(zone)
    assert archive.refresh_token == "1//refresh-token-value" and archive.folder_id == "folder-123"


def test_the_zonal_pastor_sees_the_state_but_cannot_connect_a_drive(client, db_session, report_ctx):
    from app.models import Zone

    zone = db_session.query(Zone).one()
    zonal = login(client, "zonal@example.org")
    body = {"refresh_token": "1//refresh-token-value", "folder_id": "folder-123"}
    assert client.put(f"/api/zones/{zone.id}/drive", json=body, headers=zonal).status_code == 403
    assert client.get(f"/api/zones/{zone.id}/drive", headers=zonal).json()["configured"] is False


def test_pastors_cannot_connect_a_drive(client, db_session, report_ctx):
    from app.models import Zone

    zone = db_session.query(Zone).one()
    response = client.put(
        f"/api/zones/{zone.id}/drive",
        json={"refresh_token": "1//refresh-token-value", "folder_id": "folder-123"},
        headers=report_ctx["pastor"],
    )
    assert response.status_code == 403


def test_google_client_creates_folders_and_uploads(monkeypatch):
    settings = __import__("app.core.config", fromlist=["get_settings"]).get_settings()
    monkeypatch.setattr(settings, "google_drive_folder_id", "root")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "tok"})
        if request.url.path == "/drive/v3/files" and request.method == "GET":
            return httpx.Response(200, json={"files": []})
        if request.url.path == "/drive/v3/files":
            return httpx.Response(200, json={"id": "folder-id"})
        assert request.headers["authorization"] == "Bearer tok"
        assert b"receipt-bytes" in request.content
        return httpx.Response(200, json={"id": "f1", "webViewLink": "https://drive/f1"})

    client = GoogleDriveArchive(httpx.Client(transport=httpx.MockTransport(handler)))
    result = client.upload(["Church", "2026-10"], "r.png", "image/png", b"receipt-bytes")
    assert result == DriveFile("f1", "https://drive/f1")
    assert seen.count(("POST", "/drive/v3/files")) == 2  # two folders created
