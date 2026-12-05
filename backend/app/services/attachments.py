"""Receipt validation and life cycle (upload checks, deletion, clean-up)."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Attachment, Observation
from app.services.storage import get_storage

# content type -> (format, magic number prefix check)
ALLOWED = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "application/pdf": "pdf",
}


def detect_format(data: bytes) -> str | None:
    """Trust the file content, never the extension or the declared type."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def validate_upload(data: bytes, declared_type: str | None) -> str:
    settings = get_settings()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file is empty")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            413,
            f"The file is larger than {settings.max_upload_mb} MB",
        )
    detected = detect_format(data)
    if detected is None or ALLOWED.get(declared_type or "") not in (detected, None):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only JPG, PNG, WEBP or PDF files are accepted"
        )
    return detected


def remove_attachment(db: Session, attachment: Attachment) -> None:
    """Delete the file from storage first, then the database row."""
    get_storage().delete(attachment.storage_key, attachment.resource_type)
    db.execute(
        update(Observation)
        .where(Observation.attachment_id == attachment.id)
        .values(attachment_id=None)
    )
    db.delete(attachment)


def purge_lines(db: Session, report_id: uuid.UUID, line_ids: set[uuid.UUID]) -> None:
    """Remove receipts of lines that no longer exist in the report."""
    if not line_ids:
        return
    rows = db.scalars(
        select(Attachment).where(
            Attachment.report_id == report_id, Attachment.line_id.in_(line_ids)
        )
    )
    for attachment in rows:
        remove_attachment(db, attachment)


def stale_attachments(db: Session, older_than_days: int) -> list[Attachment]:
    """Receipts old enough to be archived/cleaned and not pinned by the zonal pastor."""
    limit = datetime.now(UTC) - timedelta(days=older_than_days)
    return list(
        db.scalars(
            select(Attachment).where(
                Attachment.created_at < limit,
                Attachment.retain.is_(False),
                Attachment.archived_at.is_(None),
            )
        )
    )
