import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status

from app.api.deps import DbSession
from app.core.config import get_settings
from app.services import archiver, attachments, backup, reminders, throttle

router = APIRouter(prefix="/jobs", tags=["jobs"])


def require_jobs_token(authorization: Annotated[str | None, Header()] = None) -> None:
    """Scheduled jobs authenticate with a shared secret, not with a user session."""
    expected = get_settings().jobs_token
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Scheduled jobs are disabled")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid jobs token")


@router.post("/reminders", dependencies=[Depends(require_jobs_token)])
def run_reminders(db: DbSession) -> dict[str, int]:
    return reminders.send_due_reminders(db)


@router.get("/attachments/stale", dependencies=[Depends(require_jobs_token)])
def stale_attachments(
    db: DbSession, days: Annotated[int | None, Query(ge=1, le=3650)] = None
) -> dict[str, int]:
    """Report how many receipts are old enough to be archived (read only for now)."""
    days = days or get_settings().archive_after_days
    return {"days": days, "count": len(attachments.stale_attachments(db, days))}


@router.post("/attachments/archive", dependencies=[Depends(require_jobs_token)])
def archive_receipts(db: DbSession) -> dict[str, int]:
    """Copy old receipts to Google Drive and free the working storage."""
    result = archiver.archive_stale_receipts(db)
    if result["failed"] and not result["archived"]:
        # nothing worked: the scheduled run has to show up as failed
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "No receipt could be archived")
    return result


@router.post("/backup", dependencies=[Depends(require_jobs_token)])
def run_backup(db: DbSession) -> dict[str, object]:
    """Encrypted copy of the whole database to Google Drive (folder "Respaldos")."""
    throttle.purge(db)
    return backup.run_backup(db)
