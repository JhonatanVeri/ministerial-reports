import json

import pytest
from sqlalchemy.orm import sessionmaker

from app.db import Base, build_engine
from app.models import Role
from app.services import backup
from app.services.drive import DriveFile, set_archive
from tests.test_login_protection import make_user


class FakeDrive:
    def __init__(self):
        self.files = []

    def upload(self, path, name, content_type, data):
        self.files.append((path, name, data))
        return DriveFile("file-1", "")


@pytest.fixture()
def drive():
    fake = FakeDrive()
    set_archive(fake)
    yield fake
    set_archive(None)


def test_backup_is_encrypted_and_restorable_data(db_session, drive):
    make_user(db_session, "zonal@example.org", Role.ZONAL)
    result = backup.run_backup(db_session)
    assert result["status"] == "ok" and result["rows"] >= 1
    path, name, blob = drive.files[0]
    assert path == ["Respaldos"] and name.endswith(".mrb")
    assert b"zonal@example.org" not in blob  # nothing readable without the passphrase
    opened = backup.open_sealed(blob)
    assert [u["email"] for u in opened["tables"]["users"]] == ["zonal@example.org"]
    assert "login_throttles" not in opened["tables"]


def test_a_tampered_or_foreign_file_is_rejected(db_session, drive):
    backup.run_backup(db_session)
    blob = drive.files[0][2]
    with pytest.raises(ValueError):
        backup.open_sealed(b"not a backup")
    with pytest.raises(Exception):  # noqa: B017 - authentication tag mismatch
        backup.open_sealed(blob[:-1] + bytes([blob[-1] ^ 1]))


def test_job_requires_the_token_and_skips_without_drive(client, db_session, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "jobs_token", "secret-jobs")
    assert client.post("/api/jobs/backup").status_code == 401
    ok = client.post("/api/jobs/backup", headers={"Authorization": "Bearer secret-jobs"})
    assert ok.status_code == 200 and ok.json()["status"] == "skipped"


def test_a_backup_can_be_restored_into_an_empty_database(client, db_session, drive):
    from tests.test_exports import _ready

    _ready(client, db_session)  # a zone, a church, users and a report with its lines
    backup.run_backup(db_session)
    payload = backup.open_sealed(drive.files[0][2])

    fresh = build_engine("sqlite://")
    Base.metadata.create_all(fresh)
    with sessionmaker(bind=fresh)() as target:
        assert backup.restore(target, payload) == sum(len(r) for r in payload["tables"].values())
        again = backup.dump(target)["tables"]
        with pytest.raises(ValueError, match="not empty"):
            backup.restore(target, payload)  # it never writes over existing data
    filled = {name for name, rows in again.items() if rows}
    assert {"users", "zones", "churches", "reports", "report_services"} <= filled

    def text(tables):  # PostgreSQL keeps the time zone of a timestamp, SQLite does not
        return json.dumps(tables, default=backup._default, sort_keys=True).replace("+00:00", "")

    assert text(again) == text(payload["tables"])


def test_only_the_newest_backups_are_kept_and_a_prune_failure_does_not_fail_the_backup(
    db_session, drive
):
    calls = []
    drive.prune = lambda path, keep: calls.append((path, keep)) or 4
    assert backup.run_backup(db_session)["pruned"] == 4
    assert calls == [(["Respaldos"], 30)]

    def broken(path, keep):
        raise RuntimeError("drive down")

    drive.prune = broken
    assert backup.run_backup(db_session)["status"] == "ok"


def test_google_prune_deletes_everything_but_the_newest():
    import httpx

    from app.services.drive import GoogleDriveArchive

    deleted = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token" or request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "t"})
        if request.method == "DELETE":
            deleted.append(request.url.path.rsplit("/", 1)[1])
            return httpx.Response(204)
        if "mimeType = " in request.url.params.get("q", "") and "!=" not in request.url.params["q"]:
            return httpx.Response(200, json={"files": [{"id": "folder"}]})
        return httpx.Response(200, json={"files": [{"id": f"f{i}"} for i in range(5)]})

    archive = GoogleDriveArchive(
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        refresh_token="r",
        folder_id="root",
    )
    assert archive.prune(["Respaldos"], 3) == 2
    assert deleted == ["f3", "f4"]


def test_the_status_page_shows_when_the_last_backup_ran(client, db_session, drive):
    from datetime import timedelta

    from app.models import Role
    from app.models.appsetting import AppSetting
    from app.models.common import utcnow
    from tests.factories import login

    make_user(db_session, "admin@example.org", Role.ADMIN)
    admin = login(client, "admin@example.org")

    def check():
        return client.get("/api/system/status", headers=admin).json()[-1]

    assert check()["ok"] is False  # nothing yet
    backup.run_backup(db_session)
    assert check()["ok"] is True
    row = db_session.get(AppSetting, "last_backup")
    row.value = {**row.value, "at": (utcnow() - timedelta(days=3)).isoformat()}
    db_session.commit()
    assert check()["ok"] is False and "3 días" in check()["detail"]
