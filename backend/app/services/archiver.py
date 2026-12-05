"""Move old receipts from the working storage (Cloudinary) to the Google Drive archive."""

import re

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Church, Report
from app.models.common import utcnow
from app.services import attachments
from app.services.drive import get_archive
from app.services.storage import get_storage


def _clean(text: str) -> str:
    return re.sub(r"[^\w .-]+", "_", text).strip() or "file"


def archive_stale_receipts(db: Session, limit: int = 50) -> dict[str, int]:
    """Archive up to `limit` receipts older than the configured age. Safe to re-run."""
    archive = get_archive()
    if archive is None:
        return {"archived": 0, "failed": 0, "skipped": 1}
    storage = get_storage()
    archived = failed = 0
    stale = attachments.stale_attachments(db, get_settings().archive_after_days)[:limit]
    for item in stale:
        report = db.get(Report, item.report_id)
        church = db.get(Church, report.church_id) if report else None
        if report is None or church is None:
            failed += 1
            continue
        try:
            data = storage.read(item.storage_key, item.resource_type, item.file_format)
            stored = archive.upload(
                [_clean(church.name), f"{report.period:%Y-%m}"],
                f"{item.line_type}-{item.id.hex[:8]}-{_clean(item.original_name)}",
                item.content_type,
                data,
            )
        except Exception:  # noqa: BLE001 - one bad file must not stop the batch
            failed += 1
            continue
        # The Drive copy exists; only then free the working storage.
        item.drive_file_id, item.drive_url = stored.file_id, stored.web_link
        item.archived_at = utcnow()
        db.commit()
        try:
            storage.delete(item.storage_key, item.resource_type)
        except Exception:  # noqa: BLE001 - the copy is safe; the leftover can be removed later
            pass
        archived += 1
    return {"archived": archived, "failed": failed, "skipped": 0}
