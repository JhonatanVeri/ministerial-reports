"""Report life cycle: creation, editing, submission, review and visibility rules."""

import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AccessRequest,
    AccessRequestStatus,
    Attachment,
    Church,
    DirectoryEntry,
    ExpenseLine,
    HistoricalTotal,
    Observation,
    ParamKey,
    PastorAssignment,
    Report,
    ReportDonor,
    ReportEvent,
    ReportStatus,
    Rubro,
    ServiceRow,
    User,
)
from app.models.common import local_date, today_local, utcnow
from app.schemas.report import MAX_MONEY, ReportDocument, ReportUpdate
from app.services import access, activity, attachments, notifications
from app.services.calculations import ManualLine, Summary, SummaryInput, build_summary
from app.services.parameters import (
    applicable_rubros,
    deadline_for,
    free_rubros,
    month_start,
    next_month,
    percent_rubros,
    previous_month,
    resolve_parameter,
)

EDITABLE = (
    ReportStatus.DRAFT,
    ReportStatus.RETURNED,
    ReportStatus.SUBMITTED,
    ReportStatus.RECEIVED,
)


# ---------- computation ----------
def compute_summary(db: Session, report: Report) -> Summary:
    church = db.get(Church, report.church_id)
    on = report.period
    district_bp, district_round = resolve_parameter(db, church, ParamKey.DISTRICT_PCT, on)
    finca_bp, finca_round = resolve_parameter(db, church, ParamKey.FINCA_PCT, on)
    rubros = percent_rubros(applicable_rubros(db, church, report.period))
    return build_summary(
        SummaryInput(
            tithes=sum(s.tithes for s in report.services),
            offerings=sum(s.offerings for s in report.services),
            special_sunday_offering=report.special_sunday_offering,
            previous_balance=report.previous_balance,
            donors_total=sum(d.amount for d in report.donors),
            various_offerings=report.various_offerings,
            district_bp=district_bp,
            district_round=district_round,
            finca_bp=finca_bp,
            finca_round=finca_round,
            percent_rubros=[(str(r.id), r.name, r.value_bp, r.round_to, r.is_sent) for r in rubros],
            manual_lines=[ManualLine(e.name, e.amount, e.is_sent) for e in report.expenses],
            active_members=report.active_members,
            inactive_members=report.inactive_members,
        )
    )


def summary_to_dict(summary: Summary) -> dict:
    data = asdict(summary)
    data["is_consistent"] = summary.is_consistent
    return data


def current_summary(db: Session, report: Report) -> dict:
    """The figures to show: a sent report keeps those it was sent with, even if a rubro changes."""
    sent = report.status in (ReportStatus.SUBMITTED, ReportStatus.RECEIVED)
    if sent and report.snapshot:
        return report.snapshot["summary"]
    return summary_to_dict(compute_summary(db, report))


def late_days(report: Report) -> int:
    if report.due_date is None:
        return 0
    # lateness is about the first delivery: later updates do not change it
    reference = local_date(report.submitted_at) if report.submitted_at else today_local()
    return max(0, (reference - report.due_date).days)


def record_event(
    db: Session, report: Report, actor: User, event_type: str, payload: dict | None = None
) -> None:
    db.add(
        ReportEvent(
            report_id=report.id, actor_id=actor.id, event_type=event_type, payload=payload or {}
        )
    )


# ---------- visibility ----------
def _served_in(db: Session, user: User, church_id: uuid.UUID, period: date) -> bool:
    """Whether one of the user's assignments at the church covers part of that month.

    A pastor who left and came back does not gain the months someone else was in charge.
    """
    end_of_month = next_month(period) - timedelta(days=1)
    return (
        db.scalar(
            select(PastorAssignment.id)
            .where(
                PastorAssignment.user_id == user.id,
                PastorAssignment.church_id == church_id,
                PastorAssignment.start_date <= end_of_month,
                or_(PastorAssignment.end_date.is_(None), PastorAssignment.end_date >= period),
            )
            .limit(1)
        )
        is not None
    )


def has_access_grant(db: Session, user: User, church_id: uuid.UUID, period: date) -> bool:
    return (
        db.scalar(
            select(AccessRequest.id).where(
                AccessRequest.requester_id == user.id,
                AccessRequest.church_id == church_id,
                AccessRequest.period == period,
                AccessRequest.status == AccessRequestStatus.APPROVED,
            )
        )
        is not None
    )


def can_edit(db: Session, user: User, report: Report) -> bool:
    return report.church_id in access.assigned_church_ids(db, user)


def can_view_live(db: Session, user: User, report: Report) -> bool:
    """Assigned pastors see the months they served, plus the ones the zonal opened."""
    if not can_edit(db, user, report):
        return False
    if _served_in(db, user, report.church_id, report.period):
        return True
    return has_access_grant(db, user, report.church_id, report.period)


def can_view_snapshot(db: Session, user: User, report: Report) -> bool:
    """A zonal pastor opens a report only after marking it as received."""
    church = db.get(Church, report.church_id)
    return church.zone_id in access.zonal_zone_ids(db, user) and report.received_at is not None


def get_report(db: Session, user: User, report_id: uuid.UUID) -> tuple[Report, bool]:
    """Return (report, live). `live` is False when only the last sent copy may be shown."""
    report = db.get(Report, report_id)
    if report is not None:
        if can_view_live(db, user, report):
            return report, True
        if can_view_snapshot(db, user, report):
            return report, False
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found")


def require_editor(db: Session, user: User, report_id: uuid.UUID) -> Report:
    report, live = get_report(db, user, report_id)
    if not live or not can_edit(db, user, report):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot edit this report")
    return report


# ---------- delete ----------
def delete_draft(db: Session, user: User, report: Report) -> None:
    """Removes a report that was never sent (created by mistake). Sent reports are never deleted."""
    if report.status != ReportStatus.DRAFT or report.submitted_at or report.received_at:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Only a report that was never sent can be deleted"
        )
    church = db.get(Church, report.church_id)
    files = [
        attachments.remove_attachment(db, attachment)
        for attachment in db.scalars(select(Attachment).where(Attachment.report_id == report.id))
    ]
    db.execute(delete(Observation).where(Observation.report_id == report.id))
    db.execute(delete(ReportEvent).where(ReportEvent.report_id == report.id))
    activity.record(
        db,
        user,
        "report_deleted",
        f"{church.name if church else ''} · {report.period:%Y-%m}",
        church.zone_id if church else None,
    )
    db.delete(report)
    db.commit()
    attachments.delete_files(files)


# ---------- create ----------
def create_report(
    db: Session, user: User, church_id: uuid.UUID, period: date, copy_from_previous: bool
) -> Report:
    church = access.ensure_can_edit_church(db, user, church_id)
    if period.day != 1:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "The period must be the first day of a month"
        )
    if period > month_start(today_local()):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Reports cannot be created for future months"
        )
    exists = db.scalar(
        select(Report.id).where(Report.church_id == church.id, Report.period == period)
    )
    if exists is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "A report for that month already exists")
    historical = db.scalar(
        select(HistoricalTotal.id).where(
            HistoricalTotal.church_id == church.id, HistoricalTotal.period == period
        )
    )
    if historical is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "That month already has a historical total; remove it first",
        )

    if not _served_in(db, user, church.id, period) and not has_access_grant(
        db, user, church.id, period
    ):
        # Otherwise the pastor could create a report that he is then not allowed to open.
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You were not in charge of this church that month; ask the zonal pastor for access",
        )

    previous_period = previous_month(period)
    previous = db.scalar(
        select(Report).where(Report.church_id == church.id, Report.period == previous_period)
    )
    previous_visible = previous is not None and can_view_live(db, user, previous)

    report = Report(
        church_id=church.id,
        period=period,
        place=church.place,
        pastor_name=user.full_name,
        created_by=user.id,
        due_date=deadline_for(db, church, period),
    )
    if previous is not None:
        # The balance is a number the church carries forward, not private report content.
        report.previous_balance = current_summary(db, previous)["cash_balance"]
    db.add(report)
    db.flush()

    current = {r.id: r for r in free_rubros(applicable_rubros(db, church, period))}
    carried = [
        line
        for line in (previous.expenses if previous is not None else [])
        if line.rubro_id is None or line.rubro_id in current
    ]
    position = 0
    if previous is not None and copy_from_previous and previous_visible:
        for donor in previous.donors:
            db.add(
                ReportDonor(
                    report_id=report.id,
                    directory_id=donor.directory_id,
                    full_name=donor.full_name,
                    document_id=donor.document_id,
                    amount=donor.amount,
                )
            )
        for line in carried:
            db.add(
                ExpenseLine(
                    report_id=report.id,
                    rubro_id=line.rubro_id,
                    name=line.name,
                    amount=line.amount,
                    is_sent=current[line.rubro_id].is_sent
                    if line.rubro_id in current
                    else line.is_sent,
                    position=position,
                )
            )
            position += 1
    elif previous is not None and copy_from_previous:
        # New pastor: only the structure (names), never amounts or donor figures.
        for line in carried:
            db.add(
                ExpenseLine(
                    report_id=report.id,
                    rubro_id=line.rubro_id,
                    name=line.name,
                    amount=0,
                    is_sent=current[line.rubro_id].is_sent
                    if line.rubro_id in current
                    else line.is_sent,
                    position=position,
                )
            )
            position += 1

    present = {
        e.rubro_id
        for e in db.scalars(select(ExpenseLine).where(ExpenseLine.report_id == report.id))
    }
    for rubro in free_rubros(applicable_rubros(db, church, period)):
        if rubro.id not in present:
            db.add(
                ExpenseLine(
                    report_id=report.id,
                    rubro_id=rubro.id,
                    name=rubro.name,
                    amount=0,
                    is_sent=rubro.is_sent,
                    position=position,
                )
            )
            position += 1

    record_event(db, report, user, "created", {"copy_from_previous": copy_from_previous})
    db.commit()
    db.refresh(report)
    return report


# ---------- update ----------
SCALARS = [
    "place",
    "pastor_name",
    "converts",
    "reinstated",
    "integrated",
    "transferred",
    "retired",
    "baptized_water",
    "baptized_spirit",
    "divine_healing",
    "lay_members",
    "deaths",
    "active_members",
    "inactive_members",
    "adherents",
    "averages",
    "previous_balance",
    "special_sunday_offering",
    "various_offerings",
]


def _sync(
    db: Session, report: Report, relation: str, model, items, fields: list[str]
) -> set[uuid.UUID]:
    """Upsert children by id and return the ids of the ones that were removed."""
    existing = {row.id: row for row in getattr(report, relation)}
    keep: set[uuid.UUID] = set()
    for position, item in enumerate(items):
        row = existing.get(item.id) if item.id else None
        if row is None:
            row = model(report_id=report.id)
            if item.id:
                row.id = item.id
            getattr(report, relation).append(row)
        for field in fields:
            setattr(row, field, getattr(item, field))
        if hasattr(row, "position"):
            row.position = position
        keep.add(row.id)
    removed = set(existing) - keep
    for row_id in removed:
        getattr(report, relation).remove(existing[row_id])
    return removed


def _claim_version(db: Session, report: Report, expected: int) -> None:
    """Take the next version in one statement, so two saves cannot both pass the check.

    The update also locks the row until commit; the report is then re-read so a review made in
    the meantime is not overwritten.
    """
    claimed = db.execute(
        update(Report)
        .where(Report.id == report.id, Report.version == expected)
        .values(version=expected + 1)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.refresh(report)
    if not claimed:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={"message": "The report changed since you loaded it", "version": report.version},
        )


def _lock(db: Session, report: Report) -> None:
    """Re-read the report holding its row, so workflow steps see the latest saved state."""
    db.refresh(report, with_for_update=True)


def _ensure_sendable(db: Session, report: Report) -> None:
    """What a report must satisfy while the zonal pastor can receive it."""
    if not report.services:
        raise HTTPException(422, "Add at least one meeting date")
    summary = compute_summary(db, report)
    if not summary.is_consistent:
        raise HTTPException(
            422,
            detail={
                "message": "Donors and offerings do not match the collected amounts",
                "tithes_match": summary.tithes_match,
                "offerings_match": summary.offerings_match,
            },
        )


def required_rubros(db: Session, report: Report) -> dict[uuid.UUID, Rubro]:
    """The zone's free-amount rubros that apply to this report: the pastor only types the amount."""
    church = db.get(Church, report.church_id)
    return {r.id: r for r in free_rubros(applicable_rubros(db, church, report.period))}


def _protect_zone_rubros(db: Session, report: Report, payload: ReportUpdate) -> None:
    required = required_rubros(db, report)
    for line in payload.expenses:
        if line.rubro_id in required:
            line.name = required[line.rubro_id].name
            line.is_sent = required[line.rubro_id].is_sent
    present = {line.rubro_id for line in report.expenses} & set(required)
    if present - {line.rubro_id for line in payload.expenses}:
        db.rollback()  # the version was already claimed
        raise HTTPException(422, "A required expense category is missing")


def update_report(db: Session, user: User, report: Report, payload: ReportUpdate) -> Report:
    _claim_version(db, report, payload.version)
    for field in SCALARS:
        setattr(report, field, getattr(payload, field))

    directory_ids = {d.directory_id for d in payload.donors if d.directory_id}
    if directory_ids:
        owned = set(
            db.scalars(
                select(DirectoryEntry.id).where(
                    DirectoryEntry.church_id == report.church_id,
                    DirectoryEntry.id.in_(directory_ids),
                )
            )
        )
        if owned != directory_ids:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "A donor is not in this church's directory"
            )

    rubro_ids = {e.rubro_id for e in payload.expenses if e.rubro_id}
    if rubro_ids:
        zone_id = db.get(Church, report.church_id).zone_id
        known = set(
            db.scalars(select(Rubro.id).where(Rubro.zone_id == zone_id, Rubro.id.in_(rubro_ids)))
        )
        if known != rubro_ids:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown expense category")

    _protect_zone_rubros(db, report, payload)
    month = (report.period.year, report.period.month)
    if any((s.date.year, s.date.month) != month for s in payload.services):
        db.rollback()
        raise HTTPException(422, "Every meeting date must belong to the report month")

    removed = _sync(
        db,
        report,
        "services",
        ServiceRow,
        payload.services,
        ["date", "kind", "adults", "children", "tithes", "offerings"],
    )
    removed |= _sync(
        db,
        report,
        "donors",
        ReportDonor,
        payload.donors,
        ["directory_id", "full_name", "document_id", "amount"],
    )
    removed |= _sync(
        db,
        report,
        "expenses",
        ExpenseLine,
        payload.expenses,
        ["rubro_id", "name", "amount", "is_sent"],
    )
    if report.status == ReportStatus.RECEIVED:
        report.status = ReportStatus.DRAFT  # edited after review: must be sent again as an update
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A row belongs to another report") from None
    if report.status == ReportStatus.SUBMITTED:
        try:
            _ensure_sendable(db, report)
        except HTTPException:
            db.rollback()
            raise
    if abs(compute_summary(db, report).cash_balance) > MAX_MONEY:
        db.rollback()  # next month could not store it as its previous balance
        raise HTTPException(422, "The amounts add up to more than the system can hold")
    # Only after validation: deleting stored files cannot be rolled back.
    files = attachments.purge_lines(db, report.id, removed)
    if report.status == ReportStatus.SUBMITTED:
        report.snapshot = build_snapshot(db, report)  # not yet received: changes show up directly
    record_event(db, report, user, "updated", {"version": report.version})
    db.commit()
    attachments.delete_files(files)
    db.refresh(report)
    return report


def carried_balance(db: Session, report: Report) -> int | None:
    """Closing balance of the month before, to warn when the typed one no longer matches."""
    previous = db.scalar(
        select(Report).where(
            Report.church_id == report.church_id, Report.period == previous_month(report.period)
        )
    )
    return None if previous is None else current_summary(db, previous)["cash_balance"]


def build_snapshot(db: Session, report: Report) -> dict:
    db.refresh(report)
    document = ReportDocument.model_validate(report).model_dump(mode="json")
    files = db.scalars(select(Attachment.id).where(Attachment.report_id == report.id))
    return {
        "document": document,
        "summary": summary_to_dict(compute_summary(db, report)),
        "attachments": [str(file_id) for file_id in files],
    }


def sent_with(report: Report, attachment: Attachment) -> bool:
    """Whether the receipt belongs to the copy the zonal pastor is looking at."""
    listed = (report.snapshot or {}).get("attachments")
    if listed is not None:
        return str(attachment.id) in listed
    # copies sent before the list was recorded
    return report.submitted_at is None or _utc(attachment.created_at) <= _utc(report.submitted_at)


def refresh_sent_copy(db: Session, report: Report) -> None:
    """While sent but not yet received, what changes shows up directly."""
    if report.status == ReportStatus.SUBMITTED:
        db.flush()
        report.snapshot = build_snapshot(db, report)


def _utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


# ---------- workflow ----------
def submit_report(db: Session, user: User, report: Report) -> Report:
    _lock(db, report)
    if report.status not in (ReportStatus.DRAFT, ReportStatus.RETURNED):
        raise HTTPException(status.HTTP_409_CONFLICT, "The report was already sent")
    _ensure_sendable(db, report)
    was_received = report.received_at is not None
    report.snapshot = build_snapshot(db, report)
    report.submitted_at = report.submitted_at or utcnow()
    report.status = ReportStatus.RECEIVED if was_received else ReportStatus.SUBMITTED
    event = "update_sent" if was_received else "submitted"
    record_event(db, report, user, event, {"version": report.version})
    db.commit()
    notifications.notify_zonal(db, report, updated=was_received)
    return report


def receive_report(db: Session, user: User, report: Report) -> Report:
    _lock(db, report)
    if report.status != ReportStatus.SUBMITTED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only sent reports can be received")
    submitter = db.scalar(
        select(ReportEvent.actor_id)
        .where(ReportEvent.report_id == report.id, ReportEvent.event_type == "submitted")
        .order_by(ReportEvent.created_at.desc())
    )
    report.status = ReportStatus.RECEIVED
    report.received_at = utcnow()
    report.received_by = user.id
    report.self_reviewed = submitter == user.id
    record_event(db, report, user, "received", {"self_reviewed": report.self_reviewed})
    db.commit()
    return report


def return_report(
    db: Session, user: User, report: Report, text: str, attachment_id: uuid.UUID | None
) -> Observation:
    _lock(db, report)
    if report.status not in (ReportStatus.SUBMITTED, ReportStatus.RECEIVED):
        raise HTTPException(status.HTTP_409_CONFLICT, "Only sent reports can be returned")
    if attachment_id is not None:
        attachment = db.get(Attachment, attachment_id)
        if attachment is None or attachment.report_id != report.id:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "That receipt is not part of this report"
            )
    observation = Observation(
        report_id=report.id, author_id=user.id, text=text, attachment_id=attachment_id
    )
    db.add(observation)
    report.status = ReportStatus.RETURNED
    report.received_at = None  # it must be sent and received again
    report.received_by = None
    record_event(db, report, user, "returned", {"observation": text[:200]})
    db.commit()
    notifications.notify_pastors(db, report, text)
    return observation


def effective_status(report: Report) -> tuple[str, bool]:
    """Status shown to the zonal pastor and whether an update is pending behind it."""
    if report.status == ReportStatus.DRAFT and report.received_at is not None:
        return ReportStatus.RECEIVED.value, True
    return report.status.value, False


def period_label(period: date) -> str:
    return period.strftime("%Y-%m")


def now() -> datetime:
    return utcnow()


def mark_changed_after_review(report: Report) -> None:
    """Changing receipts of a received report is an update that must be sent again."""
    if report.status == ReportStatus.RECEIVED:
        report.status = ReportStatus.DRAFT
