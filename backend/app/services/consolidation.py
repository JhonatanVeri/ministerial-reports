"""Zone-level views for the zonal pastor: monthly overview and consolidated totals."""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Church, Report, ReportStatus
from app.models.common import local_date, today_local
from app.schemas.report import ReportListItem
from app.services.parameters import deadline_for

TOTAL_FIELDS = [
    "tithes",
    "offerings",
    "total_entries",
    "district",
    "finca",
    "total_expenses",
    "total_to_send",
    "cash_balance",
]
DOCUMENT_FIELDS = [
    "converts",
    "reinstated",
    "baptized_water",
    "baptized_spirit",
    "deaths",
    "active_members",
    "inactive_members",
]


def zone_overview(db: Session, zone_id: uuid.UUID, period: date) -> list[ReportListItem]:
    # a church closed later keeps its place in the months it did report
    reported = select(Report.church_id).where(
        Report.period == period, Report.received_at.is_not(None)
    )
    churches = db.scalars(
        select(Church)
        .where(Church.zone_id == zone_id, Church.is_active.is_(True) | Church.id.in_(reported))
        .order_by(Church.name)
    ).all()
    reports = {
        r.church_id: r
        for r in db.scalars(
            select(Report).where(
                Report.period == period, Report.church_id.in_([c.id for c in churches])
            )
        )
    }
    items = []
    for church in churches:
        report = reports.get(church.id)
        due = report.due_date if report and report.due_date else deadline_for(db, church, period)
        if report is None or (report.status == ReportStatus.DRAFT and report.received_at is None):
            # Drafts are private to the pastor: the zonal only knows the report is not sent yet.
            late = max(0, (today_local() - due).days)
            items.append(
                ReportListItem(
                    id=None,
                    church_id=church.id,
                    church_name=church.name,
                    pastor_name="",
                    period=period,
                    status="missing",
                    due_date=due,
                    late_days=late,
                    submitted_at=None,
                )
            )
            continue
        pending = report.status == ReportStatus.DRAFT
        late = max(
            0,
            (
                (local_date(report.submitted_at) if report.submitted_at else today_local()) - due
            ).days,
        )
        items.append(
            ReportListItem(
                id=report.id,
                church_id=church.id,
                church_name=church.name,
                pastor_name=report.pastor_name,
                period=period,
                status=ReportStatus.RECEIVED.value if pending else report.status.value,
                due_date=due,
                late_days=late,
                submitted_at=report.submitted_at,
                pending_update=pending,
            )
        )
    return items


def consolidate(db: Session, zone_id: uuid.UUID, period: date) -> dict:
    """Totals of the reports the zonal pastor already received (last sent copy of each)."""
    overview = zone_overview(db, zone_id, period)
    totals = dict.fromkeys(TOTAL_FIELDS + DOCUMENT_FIELDS, 0)
    rows = []
    received_ids = [i.id for i in overview if i.id and i.status == ReportStatus.RECEIVED.value]
    reports = (
        {r.id: r for r in db.scalars(select(Report).where(Report.id.in_(received_ids)))}
        if received_ids
        else {}
    )
    for item in overview:
        if item.id is None or item.status != ReportStatus.RECEIVED.value:
            continue
        report = reports[item.id]
        snapshot = report.snapshot or {}
        summary, document = snapshot.get("summary", {}), snapshot.get("document", {})
        row = {"church_id": str(item.church_id), "church_name": item.church_name}
        for field in TOTAL_FIELDS:
            row[field] = summary.get(field, 0)
            totals[field] += row[field]
        for field in DOCUMENT_FIELDS:
            row[field] = document.get(field, 0)
            totals[field] += row[field]
        rows.append(row)
    counts = {"total": len(overview)}
    for state in ("received", "submitted", "returned", "missing"):
        counts[state] = sum(1 for i in overview if i.status == state)
    counts["late"] = sum(1 for i in overview if i.late_days > 0 and i.status != "received")
    pending = [
        {
            "church_id": str(i.church_id),
            "church_name": i.church_name,
            "status": i.status,
            "late_days": i.late_days,
        }
        for i in overview
        if i.status != ReportStatus.RECEIVED.value
    ]
    return {
        "period": period.isoformat(),
        "counts": counts,
        "totals": totals,
        "churches": rows,
        "pending": pending,
    }
