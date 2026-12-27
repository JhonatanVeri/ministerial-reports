import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, require_roles
from app.models import (
    AccessRequest,
    AccessRequestStatus,
    Church,
    Observation,
    Report,
    ReportEvent,
    ReportStatus,
    Role,
    User,
    Zone,
)
from app.models.common import today_local, utcnow
from app.schemas.report import (
    AccessDecisionIn,
    AccessRequestIn,
    AccessRequestOut,
    EventOut,
    ObservationIn,
    ObservationOut,
    ReportCreate,
    ReportDocument,
    ReportListItem,
    ReportOut,
    ReportUpdate,
    SummaryOut,
)
from app.services import access, analytics, consolidation, exports
from app.services import reports as service

router = APIRouter(tags=["reports"])
FieldStaff = Depends(require_roles(Role.PASTOR, Role.ZONAL))
Zonal = Depends(require_roles(Role.ZONAL))


def _out(db, user, report: Report, live: bool) -> ReportOut:
    church = db.get(Church, report.church_id)
    if live:
        document = ReportDocument.model_validate(report)
        summary = SummaryOut(**service.current_summary(db, report))
        pending, report_status = False, report.status
    else:
        snapshot = report.snapshot or {}
        document = ReportDocument.model_validate(snapshot["document"])
        summary = SummaryOut(**snapshot["summary"])
        shown, pending = service.effective_status(report)
        report_status = ReportStatus(shown)
    editable = live and service.can_edit(db, user, report)
    return ReportOut(
        id=report.id,
        church_id=report.church_id,
        church_name=church.name,
        period=report.period,
        status=report_status,
        version=report.version,
        due_date=report.due_date,
        late_days=service.late_days(report),
        submitted_at=report.submitted_at,
        received_at=report.received_at,
        self_reviewed=report.self_reviewed,
        pending_update=pending,
        editable=editable,
        required_rubro_ids=list(service.required_rubros(db, report)) if editable else [],
        carried_balance=service.carried_balance(db, report) if editable else None,
        document=document,
        summary=summary,
    )


@router.post("/reports", response_model=ReportOut, status_code=201, dependencies=[FieldStaff])
def create_report(payload: ReportCreate, db: DbSession, user: CurrentUser) -> ReportOut:
    report = service.create_report(
        db, user, payload.church_id, payload.period, payload.copy_from_previous
    )
    return _out(db, user, report, live=True)


@router.get("/reports", response_model=list[ReportListItem], dependencies=[FieldStaff])
def list_reports(
    db: DbSession, user: CurrentUser, church_id: uuid.UUID | None = None, period: date | None = None
) -> list[ReportListItem]:
    stmt = select(Report, Church).join(Church, Church.id == Report.church_id)
    stmt = stmt.where(Report.church_id.in_(access.visible_church_ids(db, user)))
    if church_id:
        stmt = stmt.where(Report.church_id == church_id)
    if period:
        stmt = stmt.where(Report.period == period)
    assigned = access.assigned_church_ids(db, user)
    zones = access.zonal_zone_ids(db, user)
    items = []
    for report, church in db.execute(stmt.order_by(Report.period.desc())):
        live = service.can_view_live(db, user, report, assigned)
        if not live and not service.can_view_snapshot(db, user, report, zones):
            # the zonal knows about sent reports (listing) but not about drafts
            if report.status == ReportStatus.DRAFT and report.received_at is None:
                continue
        shown, pending = (report.status.value, False) if live else service.effective_status(report)
        items.append(
            ReportListItem(
                id=report.id,
                church_id=church.id,
                church_name=church.name,
                pastor_name=report.pastor_name,
                period=report.period,
                status=shown,
                due_date=report.due_date,
                late_days=service.late_days(report),
                submitted_at=report.submitted_at,
                pending_update=pending,
            )
        )
    return items


@router.get("/reports/{report_id}", response_model=ReportOut, dependencies=[FieldStaff])
def get_report(report_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ReportOut:
    report, live = service.get_report(db, user, report_id)
    return _out(db, user, report, live)


@router.delete(
    "/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[FieldStaff]
)
def delete_report(report_id: uuid.UUID, db: DbSession, user: CurrentUser) -> None:
    """Only the assigned pastor, and only while the report was never sent."""
    service.delete_draft(db, user, service.require_editor(db, user, report_id))


@router.put("/reports/{report_id}", response_model=ReportOut, dependencies=[FieldStaff])
def update_report(
    report_id: uuid.UUID, payload: ReportUpdate, db: DbSession, user: CurrentUser
) -> ReportOut:
    report = service.require_editor(db, user, report_id)
    return _out(db, user, service.update_report(db, user, report, payload), live=True)


@router.post("/reports/{report_id}/submit", response_model=ReportOut, dependencies=[FieldStaff])
def submit_report(report_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ReportOut:
    report = service.require_editor(db, user, report_id)
    return _out(db, user, service.submit_report(db, user, report), live=True)


def _zonal_report(db, user, report_id: uuid.UUID) -> Report:
    report = db.get(Report, report_id)
    church = db.get(Church, report.church_id) if report else None
    if church is None or church.zone_id not in access.zonal_zone_ids(db, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found")
    return report


@router.post("/reports/{report_id}/receive", response_model=ReportOut, dependencies=[Zonal])
def receive_report(report_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ReportOut:
    report = service.receive_report(db, user, _zonal_report(db, user, report_id))
    report, live = service.get_report(db, user, report.id)
    return _out(db, user, report, live)


@router.post("/reports/{report_id}/return", response_model=ObservationOut, dependencies=[Zonal])
def return_report(
    report_id: uuid.UUID, payload: ObservationIn, db: DbSession, user: CurrentUser
) -> Observation:
    report = _zonal_report(db, user, report_id)
    return service.return_report(db, user, report, payload.text, payload.attachment_id)


@router.get(
    "/reports/{report_id}/observations",
    response_model=list[ObservationOut],
    dependencies=[FieldStaff],
)
def list_observations(report_id: uuid.UUID, db: DbSession, user: CurrentUser):
    report, _ = service.get_report(db, user, report_id)
    stmt = select(Observation).where(Observation.report_id == report.id)
    return list(db.scalars(stmt.order_by(Observation.created_at)))


@router.post(
    "/reports/{report_id}/observations/{observation_id}/resolve",
    response_model=ObservationOut,
    dependencies=[FieldStaff],
)
def resolve_observation(
    report_id: uuid.UUID, observation_id: uuid.UUID, db: DbSession, user: CurrentUser
) -> Observation:
    report = service.require_editor(db, user, report_id)
    observation = db.get(Observation, observation_id)
    if observation is None or observation.report_id != report.id:
        raise HTTPException(404, "Observation not found")
    observation.resolved = True
    service.record_event(db, report, user, "observation_resolved", {"id": str(observation.id)})
    db.commit()
    return observation


@router.get(
    "/reports/{report_id}/history", response_model=list[EventOut], dependencies=[FieldStaff]
)
def report_history(report_id: uuid.UUID, db: DbSession, user: CurrentUser):
    report, _ = service.get_report(db, user, report_id)
    stmt = select(ReportEvent).where(ReportEvent.report_id == report.id)
    return list(db.scalars(stmt.order_by(ReportEvent.created_at)))


# ---------- zone views ----------
def _check_month(period: date) -> None:
    if not 2000 <= period.year <= 2100:
        raise HTTPException(422, "That month is out of range")


@router.get("/zones/{zone_id}/overview", response_model=list[ReportListItem], dependencies=[Zonal])
def zone_overview(zone_id: uuid.UUID, period: date, db: DbSession, user: CurrentUser):
    _check_month(period)
    access.ensure_can_manage_zone(db, user, zone_id)
    return consolidation.zone_overview(db, zone_id, period.replace(day=1))


@router.get("/zones/{zone_id}/consolidated", dependencies=[Zonal])
def zone_consolidated(zone_id: uuid.UUID, period: date, db: DbSession, user: CurrentUser):
    _check_month(period)
    if db.get(Zone, zone_id) is None:
        raise HTTPException(404, "Zone not found")
    access.ensure_can_manage_zone(db, user, zone_id)
    return consolidation.consolidate(db, zone_id, period.replace(day=1))


@router.get("/zones/{zone_id}/consolidated/export", dependencies=[Zonal])
def export_zone_consolidated(
    zone_id: uuid.UUID,
    period: date,
    format: Literal["xlsx", "pdf"],
    db: DbSession,
    user: CurrentUser,
) -> Response:
    _check_month(period)
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(404, "Zone not found")
    access.ensure_can_manage_zone(db, user, zone_id)
    period = period.replace(day=1)
    data = consolidation.consolidate(db, zone_id, period)
    build = exports.build_consolidated_xlsx if format == "xlsx" else exports.build_consolidated_pdf
    slug = "".join(c if c.isalnum() else "-" for c in zone.name.lower()).strip("-")
    filename = f"consolidado-{slug}-{period:%Y-%m}.{format}"
    return Response(
        build(zone.name, period, data),
        media_type=MEDIA[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/zones/{zone_id}/analytics", dependencies=[Zonal])
def zone_analytics(
    zone_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    start: date | None = None,
    end: date | None = None,
):
    """Trends, compliance and church comparison (default: the last six months)."""
    if db.get(Zone, zone_id) is None:
        raise HTTPException(404, "Zone not found")
    access.ensure_can_manage_zone(db, user, zone_id)
    end = (end or today_local()).replace(day=1)
    start = (start or analytics.shift_months(end, -5)).replace(day=1)
    if start > end:
        raise HTTPException(422, "start must not be after end")
    if len(analytics.month_range(start, end)) > analytics.MAX_MONTHS:
        raise HTTPException(422, f"The range is limited to {analytics.MAX_MONTHS} months")
    return analytics.analytics(db, zone_id, start, end)


# ---------- access to previous reports ----------
@router.post(
    "/access-requests", response_model=AccessRequestOut, status_code=201, dependencies=[FieldStaff]
)
def request_access(payload: AccessRequestIn, db: DbSession, user: CurrentUser) -> AccessRequest:
    access.ensure_can_edit_church(db, user, payload.church_id)
    request = AccessRequest(
        requester_id=user.id, church_id=payload.church_id, period=payload.period.replace(day=1)
    )
    db.add(request)
    db.commit()
    return request


@router.get("/access-requests", response_model=list[AccessRequestOut], dependencies=[FieldStaff])
def list_access_requests(db: DbSession, user: CurrentUser) -> list[AccessRequestOut]:
    stmt = select(AccessRequest).order_by(AccessRequest.created_at.desc())
    if user.role == Role.ZONAL:
        stmt = stmt.where(AccessRequest.church_id.in_(access.zone_church_ids(db, user)))
    else:
        stmt = stmt.where(AccessRequest.requester_id == user.id)
    rows = list(db.scalars(stmt))
    names = dict(
        db.execute(
            select(User.id, User.full_name).where(User.id.in_([r.requester_id for r in rows]))
        ).all()
    )
    return [
        AccessRequestOut.model_validate(r).model_copy(
            update={"requester_name": names.get(r.requester_id, "")}
        )
        for r in rows
    ]


@router.post(
    "/access-requests/{request_id}/decision",
    response_model=AccessRequestOut,
    dependencies=[Zonal],
)
def decide_access(
    request_id: uuid.UUID, payload: AccessDecisionIn, db: DbSession, user: CurrentUser
) -> AccessRequest:
    request = db.get(AccessRequest, request_id)
    if request is None or request.church_id not in access.zone_church_ids(db, user):
        raise HTTPException(404, "Request not found")
    if request.status != AccessRequestStatus.PENDING:
        raise HTTPException(409, "The request was already decided")
    request.status = AccessRequestStatus.APPROVED if payload.approve else AccessRequestStatus.DENIED
    request.decided_by = user.id
    request.decided_at = utcnow()
    db.commit()
    return request


MEDIA = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


@router.get("/reports/{report_id}/export", dependencies=[FieldStaff])
def export_report(
    report_id: uuid.UUID, format: Literal["xlsx", "pdf"], db: DbSession, user: CurrentUser
) -> Response:
    """Download the report the user is allowed to see (live for pastors, last sent for zonals)."""
    report, live = service.get_report(db, user, report_id)
    out = _out(db, user, report, live)
    document = out.document.model_dump(mode="json")
    summary = out.summary.model_dump()
    build = exports.build_xlsx if format == "xlsx" else exports.build_pdf
    content = build(out.church_name, out.period, document, summary)
    slug = "".join(c if c.isalnum() else "-" for c in out.church_name.lower()).strip("-")
    filename = f"reporte-{slug}-{out.period:%Y-%m}.{format}"
    return Response(
        content,
        media_type=MEDIA[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
