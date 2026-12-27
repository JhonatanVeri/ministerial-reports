import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.models import Attachment, Church, ExpenseLine, Report, Role, ServiceRow
from app.services import attachments as service
from app.services import reports as report_service
from app.services.storage import get_storage

router = APIRouter(tags=["attachments"])
FieldStaff = Depends(require_roles(Role.PASTOR, Role.ZONAL))
Zonal = Depends(require_roles(Role.ZONAL))
LINE_MODELS = {"service": ServiceRow, "expense": ExpenseLine}


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    report_id: uuid.UUID
    line_type: str
    line_id: uuid.UUID
    original_name: str
    content_type: str
    file_format: str
    size_bytes: int
    retain: bool


class RetainIn(BaseModel):
    retain: bool


def _attachment_for(db, user, attachment_id: uuid.UUID) -> tuple[Attachment, Report, bool]:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")
    report, live = report_service.get_report(db, user, attachment.report_id)  # visibility rules
    return attachment, report, live


@router.post(
    "/reports/{report_id}/attachments",
    response_model=AttachmentOut,
    status_code=201,
    dependencies=[FieldStaff],
)
async def upload_attachment(
    report_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
    line_type: Annotated[str, Form()],
    line_id: Annotated[uuid.UUID, Form()],
) -> Attachment:
    report = report_service.require_editor(db, user, report_id)
    model = LINE_MODELS.get(line_type)
    if model is None:
        raise HTTPException(400, "line_type must be 'service' or 'expense'")
    line = db.get(model, line_id)
    if line is None or line.report_id != report.id:
        raise HTTPException(404, "The income or expense line does not exist in this report")

    settings = get_settings()
    db.refresh(report, with_for_update=True)  # one upload counts at a time
    count = db.scalar(
        select(func.count(Attachment.id)).where(
            Attachment.report_id == report.id, Attachment.line_id == line_id
        )
    )
    if count >= settings.max_attachments_per_item:
        raise HTTPException(409, f"At most {settings.max_attachments_per_item} files per item")

    data = await file.read(settings.max_upload_bytes + 1)
    detected = service.validate_upload(data, file.content_type)
    church = db.get(Church, report.church_id)
    folder = f"ministerial-reports/{church.id}/{report.period:%Y-%m}"
    stored = get_storage().upload(data, folder, detected)

    attachment = Attachment(
        report_id=report.id,
        line_type=line_type,
        line_id=line_id,
        storage_key=stored.key,
        resource_type=stored.resource_type,
        file_format=stored.file_format,
        original_name=(file.filename or f"receipt.{detected}")[:255],
        content_type=file.content_type or "application/octet-stream",
        size_bytes=stored.size,
        uploaded_by=user.id,
    )
    db.add(attachment)
    report_service.mark_changed_after_review(report)
    report_service.refresh_sent_copy(db, report)
    report_service.record_event(
        db, report, user, "attachment_added", {"name": attachment.original_name, "line": line_type}
    )
    db.commit()
    return attachment


@router.get(
    "/reports/{report_id}/attachments",
    response_model=list[AttachmentOut],
    dependencies=[FieldStaff],
)
def list_attachments(report_id: uuid.UUID, db: DbSession, user: CurrentUser):
    report, live = report_service.get_report(db, user, report_id)
    stmt = select(Attachment).where(Attachment.report_id == report.id)
    files = db.scalars(stmt.order_by(Attachment.created_at))
    return [f for f in files if live or report_service.sent_with(report, f)]


@router.get("/attachments/{attachment_id}/download", dependencies=[FieldStaff])
def download_attachment(attachment_id: uuid.UUID, db: DbSession, user: CurrentUser):
    attachment, report, live = _attachment_for(db, user, attachment_id)
    if not live and not report_service.sent_with(report, attachment):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")
    if attachment.archived_at is not None:
        if attachment.drive_file_id:
            # served by this API, so the app's permissions apply and no Drive access is needed
            url = f"/api/attachments/{attachment.id}/content"
            return {"url": url, "expires_in": 0, "archived": True}
        raise HTTPException(status.HTTP_410_GONE, "This receipt was archived")
    url = get_storage().download_url(
        attachment.storage_key, attachment.resource_type, attachment.file_format
    )
    return {"url": url, "expires_in": 300}


@router.get("/attachments/{attachment_id}/content", dependencies=[FieldStaff])
def archived_content(attachment_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Response:
    attachment, report, live = _attachment_for(db, user, attachment_id)
    if not live and not report_service.sent_with(report, attachment):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")
    archive = service.archive_of(db, attachment)
    if archive is None or not attachment.drive_file_id:
        raise HTTPException(status.HTTP_410_GONE, "This receipt was archived")
    return Response(archive.read(attachment.drive_file_id), media_type=attachment.content_type)


@router.delete(
    "/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[FieldStaff],
)
def delete_attachment(attachment_id: uuid.UUID, db: DbSession, user: CurrentUser) -> None:
    """A wrong upload is removed from storage immediately; only metadata stays in the history."""
    attachment, report, live = _attachment_for(db, user, attachment_id)
    if not live or not report_service.can_edit(db, user, report):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot change this report")
    report_service.record_event(
        db,
        report,
        user,
        "attachment_deleted",
        {"name": attachment.original_name, "line": attachment.line_type},
    )
    file = service.remove_attachment(db, attachment)
    report_service.mark_changed_after_review(report)
    report_service.refresh_sent_copy(db, report)
    db.commit()
    service.delete_files([file])


@router.post(
    "/attachments/{attachment_id}/retain", response_model=AttachmentOut, dependencies=[Zonal]
)
def retain_attachment(
    attachment_id: uuid.UUID, payload: RetainIn, db: DbSession, user: CurrentUser
) -> Attachment:
    """Pin a receipt so the clean-up job never archives it (for example during an audit)."""
    attachment, _, _ = _attachment_for(db, user, attachment_id)
    attachment.retain = payload.retain
    db.commit()
    return attachment
