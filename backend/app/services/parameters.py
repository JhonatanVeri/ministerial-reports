import uuid
from calendar import monthrange
from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Church, Parameter, ParamKey, Rubro, RubroChurch, RubroKind

# Used until the zonal pastor sets explicit values. Derived from the client's October example
# and confirmed by the client (10 %, 1 %, day 5); the zonal pastor can change them per zone.
DEFAULTS: dict[ParamKey, tuple[int, int]] = {
    ParamKey.DISTRICT_PCT: (1000, 1000),  # 10 %, rounded down to thousands
    ParamKey.FINCA_PCT: (100, 100),  # 1 %, rounded down to hundreds
    ParamKey.DEADLINE_DAY: (5, 0),
}


def month_start(day: date) -> date:
    return day.replace(day=1)


def previous_month(day: date) -> date:
    return (month_start(day) - timedelta(days=1)).replace(day=1)


def next_month(day: date) -> date:
    return (month_start(day) + timedelta(days=32)).replace(day=1)


def resolve_parameter(db: Session, church: Church, key: ParamKey, on: date) -> tuple[int, int]:
    """Return (value, round_to) in force on `on`: church override, then zone value, then default."""
    rows = db.scalars(
        select(Parameter)
        .where(
            Parameter.zone_id == church.zone_id,
            Parameter.key == key,
            Parameter.valid_from <= on,
            or_(Parameter.valid_to.is_(None), Parameter.valid_to >= on),
            or_(Parameter.church_id.is_(None), Parameter.church_id == church.id),
        )
        .order_by(Parameter.valid_from.desc())
    ).all()
    for row in rows:  # church specific first
        if row.church_id == church.id:
            return row.value, row.round_to
    for row in rows:
        return row.value, row.round_to
    return DEFAULTS[key]


def set_parameter(
    db: Session,
    zone_id: uuid.UUID,
    key: ParamKey,
    value: int,
    round_to: int,
    valid_from: date,
    church_id: uuid.UUID | None = None,
) -> Parameter:
    """Open a new value from `valid_from`, closing the one in force. Past values stay intact."""
    scope = [Parameter.zone_id == zone_id, Parameter.key == key]
    scope.append(
        Parameter.church_id.is_(None) if church_id is None else Parameter.church_id == church_id
    )
    valid_to = None
    for row in db.scalars(
        select(Parameter).where(
            *scope, or_(Parameter.valid_to.is_(None), Parameter.valid_to >= valid_from)
        )
    ):
        if row.valid_from == valid_from:
            valid_to = row.valid_to
            db.delete(row)  # same-day correction
        elif row.valid_from > valid_from:
            # a change already scheduled further ahead stays; the new value ends before it
            end = row.valid_from - timedelta(days=1)
            valid_to = end if valid_to is None else min(valid_to, end)
        else:
            row.valid_to = valid_from - timedelta(days=1)
    parameter = Parameter(
        zone_id=zone_id,
        church_id=church_id,
        key=key,
        value=value,
        round_to=round_to,
        valid_from=valid_from,
        valid_to=valid_to,
    )
    db.add(parameter)
    db.commit()
    return parameter


def deadline_for(db: Session, church: Church, period: date) -> date:
    """Due date of the report for `period`: day N of the following month."""
    after = next_month(period)
    day, _ = resolve_parameter(db, church, ParamKey.DEADLINE_DAY, after)
    return after.replace(day=min(day, monthrange(after.year, after.month)[1]))


def applicable_rubros(db: Session, church: Church, period: date) -> list[Rubro]:
    """Rubros the zonal added that apply to this church in this month."""
    candidates = db.scalars(
        select(Rubro).where(
            Rubro.zone_id == church.zone_id,
            Rubro.is_active.is_(True),
            Rubro.first_period <= period,
            or_(Rubro.last_period.is_(None), Rubro.last_period >= period),
        )
    ).all()
    selected_ids = set(
        db.scalars(select(RubroChurch.rubro_id).where(RubroChurch.church_id == church.id))
    )
    return [r for r in candidates if r.applies_to_all or r.id in selected_ids]


def percent_rubros(rubros: list[Rubro]) -> list[Rubro]:
    return [r for r in rubros if r.kind == RubroKind.PERCENT]


def free_rubros(rubros: list[Rubro]) -> list[Rubro]:
    return [r for r in rubros if r.kind == RubroKind.FREE_AMOUNT]
