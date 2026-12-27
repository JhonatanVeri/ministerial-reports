"""Zone analytics for the zonal pastor: trends, compliance and church comparison.

Only reports the zonal pastor already received count (their last sent copy), the same rule as the
consolidated view. Donor names and ID numbers never leave the report: only counts are used here.
"""

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import Church, HistoricalTotal, Report, ReportStatus
from app.models.common import local_date
from app.services import consolidation
from app.services.parameters import previous_month

MAX_MONTHS = 24
MONEY = [
    "tithes",
    "offerings",
    "total_entries",
    "district",
    "finca",
    "total_expenses",
    "total_to_send",
]
PEOPLE = ["converts", "reinstated", "baptized_water", "baptized_spirit", "deaths"]


def month_range(start: date, end: date) -> list[date]:
    start, end = start.replace(day=1), end.replace(day=1)
    months, current = [], start
    while current <= end:
        months.append(current)
        current = date(current.year + (current.month == 12), current.month % 12 + 1, 1)
    return months


def shift_months(day: date, delta: int) -> date:
    index = day.year * 12 + day.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def _change_bp(current: int, previous: int) -> int | None:
    """Change between two months in basis points (1000 = 10.00 %); None without a base."""
    return None if previous <= 0 else int((current - previous) * 10000 / previous)


def _sunday_attendance(document: dict) -> int:
    sundays = [
        s["adults"] + s["children"]
        for s in document.get("services", [])
        if s.get("kind") == "sunday"
    ]
    return sum(sundays) // len(sundays) if sundays else 0


def _add_historical(church: dict, month: dict, old: HistoricalTotal) -> None:
    """Money only: no detail exists for this month (first load of the system)."""
    church["historical_months"] += 1
    month["counts"]["historical"] += 1
    for field in ("tithes", "offerings", "total_entries", "total_expenses"):
        value = getattr(old, field)
        church[field] += value
        month[field] += value


def analytics(db: Session, zone_id: uuid.UUID, start: date, end: date) -> dict:
    months = month_range(start, end)
    reported = select(Report.church_id).where(
        Report.period.in_(months), Report.received_at.is_not(None)
    )
    loaded = select(HistoricalTotal.church_id).where(HistoricalTotal.period.in_(months))
    churches = db.scalars(
        select(Church)
        .where(
            Church.zone_id == zone_id,
            Church.is_active.is_(True) | Church.id.in_(reported) | Church.id.in_(loaded),
        )
        .order_by(Church.name)
    ).all()
    # the first report a new church owes is that of the month before it was registered
    since = {c.id: previous_month(local_date(c.created_at).replace(day=1)) for c in churches}
    received = db.scalars(
        select(Report).where(
            Report.church_id.in_([c.id for c in churches]),
            Report.period.in_(months),
            or_(
                Report.status == ReportStatus.RECEIVED,
                and_(Report.status == ReportStatus.DRAFT, Report.received_at.is_not(None)),
            ),
        )
    ).all()
    snapshots = {(r.church_id, r.period): r.snapshot or {} for r in received}
    historical = {
        (h.church_id, h.period): h
        for h in db.scalars(
            select(HistoricalTotal).where(
                HistoricalTotal.church_id.in_([c.id for c in churches]),
                HistoricalTotal.period.in_(months),
            )
        )
    }

    per_church = {
        c.id: {
            "church_id": str(c.id),
            "church_name": c.name,
            "reports_expected": 0,
            "reports_delivered": 0,
            "reports_received": 0,
            "historical_months": 0,
            "tithes_received": 0,
            "late_reports": 0,
            "active_members": 0,
            "donors_total": 0,
            **dict.fromkeys(MONEY, 0),
        }
        for c in churches
    }
    rubros: dict[str, int] = defaultdict(int)
    series = []

    for period in months:
        overview = consolidation.zone_overview(db, zone_id, period)
        month = {
            "period": period.isoformat(),
            "counts": {
                "expected": 0,
                "delivered": 0,
                "received": 0,
                "historical": 0,
                "late": 0,
                "late_delivered": 0,
            },
            **dict.fromkeys(MONEY + PEOPLE, 0),
            "active_members": 0,
            "donors": 0,
            "sunday_attendance": 0,
        }
        listed = {item.church_id for item in overview}
        for church in churches:
            old = historical.get((church.id, period))
            if old is not None and church.id not in listed:
                _add_historical(per_church[church.id], month, old)
        for item in overview:
            church = per_church[item.church_id]
            # money only months and months before the church existed owe no report
            owed = item.status != "missing" or (
                (item.church_id, period) not in historical and period >= since[item.church_id]
            )
            if owed:
                church["reports_expected"] += 1
                month["counts"]["expected"] += 1
            if item.status != "missing":
                church["reports_delivered"] += 1
                month["counts"]["delivered"] += 1
            if owed and item.late_days > 0:
                church["late_reports"] += 1
                month["counts"]["late"] += 1
                if item.status != "missing":
                    month["counts"]["late_delivered"] += 1
            snapshot = snapshots.get((item.church_id, period))
            if item.status != "received" or snapshot is None:
                old = historical.get((item.church_id, period))
                if old is not None and item.status == "missing":
                    _add_historical(church, month, old)
                continue
            church["reports_received"] += 1
            month["counts"]["received"] += 1
            summary, document = snapshot.get("summary", {}), snapshot.get("document", {})
            church["tithes_received"] += summary.get("tithes", 0)
            for field in MONEY:
                church[field] += summary.get(field, 0)
                month[field] += summary.get(field, 0)
            for field in PEOPLE:
                month[field] += document.get(field, 0)
            members = document.get("active_members", 0)
            donors = len(document.get("donors", []))
            church["active_members"] = members  # latest received month wins (months are in order)
            church["donors_total"] += donors
            month["active_members"] += members
            month["donors"] += donors
            month["sunday_attendance"] += _sunday_attendance(document)
            for expense in document.get("expenses", []):
                rubros[expense.get("name", "Sin nombre")] += expense.get("amount", 0)
        series.append(month)

    rows = []
    for church in per_church.values():
        got = church["reports_received"]
        with_data = got + church["historical_months"]
        church["avg_monthly_entries"] = church["total_entries"] // with_data if with_data else 0
        church["tithe_per_member"] = (
            church.pop("tithes_received") // got // church["active_members"]
            if got and church["active_members"]
            else None
        )
        church.pop("tithes_received", None)
        rows.append(church)

    delivered = sum(m["counts"]["delivered"] for m in series)
    late = sum(m["counts"]["late"] for m in series)
    late_delivered = sum(m["counts"]["late_delivered"] for m in series)
    kpis = {f"{field}_total": sum(m[field] for m in series) for field in MONEY + PEOPLE}
    kpis.update(
        reports_expected=sum(m["counts"]["expected"] for m in series),
        reports_delivered=delivered,
        reports_received=sum(m["counts"]["received"] for m in series),
        late_reports=late,
        on_time_rate_bp=(
            int((delivered - late_delivered) * 10000 / delivered) if delivered else None
        ),
    )
    if len(series) >= 2:
        last, before = series[-1], series[-2]
        kpis["last_month"] = {
            "period": last["period"],
            "total_entries": last["total_entries"],
            "entries_change_bp": _change_bp(last["total_entries"], before["total_entries"]),
            "total_expenses": last["total_expenses"],
            "expenses_change_bp": _change_bp(last["total_expenses"], before["total_expenses"]),
        }
    spent = sum(rubros.values())
    expenses_by_rubro = [
        {"name": name, "amount": amount, "share_bp": int(amount * 10000 / spent) if spent else 0}
        for name, amount in sorted(rubros.items(), key=lambda kv: -kv[1])
    ]
    return {
        "range": {
            "start": months[0].isoformat(),
            "end": months[-1].isoformat(),
            "months": len(months),
        },
        "kpis": kpis,
        "series": series,
        "churches": rows,
        "expenses_by_rubro": expenses_by_rubro,
    }
