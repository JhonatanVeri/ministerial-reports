import pytest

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
