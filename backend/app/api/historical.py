"""Totals of past months without a detailed report: the first load of the system.

The pastor assigned to a church types them (income and expenses of each month, no detail); the zonal
pastor can read them. A month that already has a report cannot also have a historical total.
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, require_roles
from app.models import Church, HistoricalTotal, Report, Role
from app.models.common import today_local, utcnow
from app.services import access, activity

router = APIRouter(tags=["historical"])
FieldStaff = Depends(require_roles(Role.PASTOR, Role.ZONAL))
MAX_BATCH = 36
EARLIEST = date(2000, 1, 1)


class HistoricalMonthIn(BaseModel):
    period: date
    tithes: int = Field(default=0, ge=0, le=1_000_000_000)
    offerings: int = Field(default=0, ge=0, le=1_000_000_000)
    total_expenses: int = Field(default=0, ge=0, le=1_000_000_000)

    @field_validator("period")
    @classmethod
    def first_of_month(cls, value: date) -> date:
        return value.replace(day=1)


class HistoricalBatchIn(BaseModel):
    months: list[HistoricalMonthIn] = Field(min_length=1, max_length=MAX_BATCH)


class HistoricalOut(BaseModel):
    period: date
    tithes: int
    offerings: int
    total_entries: int
    total_expenses: int


def _out(row: HistoricalTotal) -> HistoricalOut:
    return HistoricalOut(
        period=row.period,
        tithes=row.tithes,
        offerings=row.offerings,
        total_entries=row.total_entries,
        total_expenses=row.total_expenses,
    )


@router.get(
    "/churches/{church_id}/historical",
    response_model=list[HistoricalOut],
    dependencies=[FieldStaff],
)
def list_historical(church_id: uuid.UUID, db: DbSession, user: CurrentUser) -> list[HistoricalOut]:
    access.ensure_can_view_church(db, user, church_id)
    rows = db.scalars(
        select(HistoricalTotal)
        .where(HistoricalTotal.church_id == church_id)
        .order_by(HistoricalTotal.period.desc())
    ).all()
    return [_out(r) for r in rows]


@router.put(
    "/churches/{church_id}/historical",
    response_model=list[HistoricalOut],
    dependencies=[FieldStaff],
)
def save_historical(
    church_id: uuid.UUID, payload: HistoricalBatchIn, db: DbSession, user: CurrentUser
) -> list[HistoricalOut]:
    """Create or update several months at once; all of them are checked before anything is saved."""
    access.ensure_can_edit_church(db, user, church_id)
    current = today_local().replace(day=1)
    periods = [m.period for m in payload.months]
    if len(set(periods)) != len(periods):
        raise HTTPException(422, "A month appears more than once")
    for period in periods:
        if period >= current:
            raise HTTPException(422, "Historical totals are only for months before the current one")
        if period < EARLIEST:
            raise HTTPException(422, "That month is too old")
    taken = db.scalars(
        select(Report.period).where(Report.church_id == church_id, Report.period.in_(periods))
    ).all()
    if taken:
        raise HTTPException(
            409, f"{taken[0]:%Y-%m} already has a full report; edit that report instead"
        )
    existing = {
        r.period: r
        for r in db.scalars(
            select(HistoricalTotal).where(
                HistoricalTotal.church_id == church_id, HistoricalTotal.period.in_(periods)
            )
        )
    }
    saved = []
    for month in payload.months:
        row = existing.get(month.period) or HistoricalTotal(
            church_id=church_id, period=month.period, created_by=user.id
        )
        row.tithes, row.offerings, row.total_expenses = (
            month.tithes,
            month.offerings,
            month.total_expenses,
        )
        row.updated_at = utcnow()
        db.add(row)
        saved.append(row)
    church = db.get(Church, church_id)
    months = ", ".join(f"{m.period:%Y-%m}" for m in payload.months)
    activity.record(db, user, "historical_saved", f"{church.name} · {months}", church.zone_id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Those months were just saved; reload the page") from None
    return [_out(r) for r in sorted(saved, key=lambda r: r.period)]


@router.delete(
    "/churches/{church_id}/historical/{period}", status_code=204, dependencies=[FieldStaff]
)
def delete_historical(
    church_id: uuid.UUID, period: date, db: DbSession, user: CurrentUser
) -> Response:
    access.ensure_can_edit_church(db, user, church_id)
    row = db.scalar(
        select(HistoricalTotal).where(
            HistoricalTotal.church_id == church_id, HistoricalTotal.period == period.replace(day=1)
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No historical total for that month")
    db.delete(row)
    church = db.get(Church, church_id)
    target = f"{church.name} · {row.period:%Y-%m}"
    activity.record(db, user, "historical_deleted", target, church.zone_id)
    db.commit()
    return Response(status_code=204)
