import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, DbSession, require_roles
from app.models import Church, Parameter, Report, Role, Rubro, RubroChurch, RubroKind, Zone
from app.models.common import today_local
from app.schemas.params import ParameterIn, ParameterOut, RubroEdit, RubroIn, RubroOut
from app.services import access, activity
from app.services.parameters import month_start, set_parameter

router = APIRouter(tags=["parameters"])
Managers = Depends(require_roles(Role.ZONAL, Role.ADMIN))


def _zone(db, user, zone_id: uuid.UUID) -> Zone:
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(404, "Zone not found")
    access.ensure_can_manage_zone(db, user, zone_id)
    return zone


def _add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def _rubro_out(db, rubro: Rubro) -> RubroOut:
    church_ids = list(
        db.scalars(select(RubroChurch.church_id).where(RubroChurch.rubro_id == rubro.id))
    )
    out = RubroOut.model_validate(rubro)
    out.church_ids = church_ids
    return out


@router.get(
    "/zones/{zone_id}/parameters", response_model=list[ParameterOut], dependencies=[Managers]
)
def list_parameters(zone_id: uuid.UUID, db: DbSession, user: CurrentUser):
    _zone(db, user, zone_id)
    stmt = select(Parameter).where(Parameter.zone_id == zone_id)
    return list(db.scalars(stmt.order_by(Parameter.key, Parameter.valid_from.desc())))


@router.put("/zones/{zone_id}/parameters", response_model=ParameterOut, dependencies=[Managers])
def put_parameter(zone_id: uuid.UUID, payload: ParameterIn, db: DbSession, user: CurrentUser):
    _zone(db, user, zone_id)
    # Backdating is fine while setting things up, not over months that were already reviewed.
    reviewed = db.scalar(
        select(Report.id)
        .join(Church, Church.id == Report.church_id)
        .where(
            Church.zone_id == zone_id,
            Report.period >= month_start(payload.valid_from),
            Report.received_at.is_not(None),
        )
        .limit(1)
    )
    if reviewed is not None:
        raise HTTPException(409, "There are received reports from that month on")
    if payload.church_id is not None:
        church = db.get(Church, payload.church_id)
        if church is None or church.zone_id != zone_id:
            raise HTTPException(400, "The church does not belong to this zone")
    activity.record(
        db,
        user,
        "parameter_set",
        f"{payload.key.value} = {payload.value} · desde {payload.valid_from:%Y-%m}",
        zone_id,
    )
    return set_parameter(
        db,
        zone_id,
        payload.key,
        payload.value,
        payload.round_to,
        payload.valid_from,
        payload.church_id,
    )


@router.get("/zones/{zone_id}/rubros", response_model=list[RubroOut], dependencies=[Managers])
def list_rubros(zone_id: uuid.UUID, db: DbSession, user: CurrentUser):
    _zone(db, user, zone_id)
    rubros = db.scalars(select(Rubro).where(Rubro.zone_id == zone_id).order_by(Rubro.first_period))
    return [_rubro_out(db, r) for r in rubros]


@router.post(
    "/zones/{zone_id}/rubros", response_model=RubroOut, status_code=201, dependencies=[Managers]
)
def create_rubro(zone_id: uuid.UUID, payload: RubroIn, db: DbSession, user: CurrentUser):
    _zone(db, user, zone_id)
    if payload.church_ids:
        valid = set(db.scalars(select(Church.id).where(Church.zone_id == zone_id)))
        if not set(payload.church_ids) <= valid:
            raise HTTPException(400, "Some churches do not belong to this zone")
    first = month_start(payload.first_period or today_local())
    last = _add_months(first, payload.duration_months - 1) if payload.duration_months else None
    rubro = Rubro(
        zone_id=zone_id,
        name=payload.name,
        kind=payload.kind,
        value_bp=payload.value_bp,
        round_to=payload.round_to,
        is_sent=payload.is_sent,
        applies_to_all=payload.applies_to_all,
        first_period=first,
        last_period=last,
    )
    db.add(rubro)
    db.flush()
    if not payload.applies_to_all:
        for church_id in set(payload.church_ids):
            db.add(RubroChurch(rubro_id=rubro.id, church_id=church_id))
    activity.record(db, user, "rubro_created", rubro.name, zone_id)
    db.commit()
    return _rubro_out(db, rubro)


def _rubro_for(db, user, rubro_id: uuid.UUID) -> Rubro:
    rubro = db.get(Rubro, rubro_id)
    if rubro is None:
        raise HTTPException(404, "Rubro not found")
    _zone(db, user, rubro.zone_id)
    return rubro


@router.patch("/rubros/{rubro_id}", response_model=RubroOut, dependencies=[Managers])
def edit_rubro(rubro_id: uuid.UUID, payload: RubroEdit, db: DbSession, user: CurrentUser):
    """Reports already sent keep what they were sent with; the rest use the new values."""
    rubro = _rubro_for(db, user, rubro_id)
    if rubro.kind == RubroKind.PERCENT and payload.value_bp <= 0:
        raise HTTPException(422, "A percentage rubro needs a value greater than zero")
    if payload.church_ids:
        valid = set(db.scalars(select(Church.id).where(Church.zone_id == rubro.zone_id)))
        if not set(payload.church_ids) <= valid:
            raise HTTPException(400, "Some churches do not belong to this zone")
    rubro.name, rubro.round_to, rubro.is_sent = payload.name, payload.round_to, payload.is_sent
    if rubro.kind == RubroKind.PERCENT:
        rubro.value_bp = payload.value_bp
    rubro.applies_to_all = payload.applies_to_all
    db.execute(delete(RubroChurch).where(RubroChurch.rubro_id == rubro.id))
    if not payload.applies_to_all:
        for church_id in set(payload.church_ids):
            db.add(RubroChurch(rubro_id=rubro.id, church_id=church_id))
    activity.record(db, user, "rubro_edited", rubro.name, rubro.zone_id)
    db.commit()
    return _rubro_out(db, rubro)


@router.post("/rubros/{rubro_id}/reopen", response_model=RubroOut, dependencies=[Managers])
def reopen_rubro(rubro_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Apply the rubro again, permanently, from the month it stopped (reopens an ended one)."""
    rubro = _rubro_for(db, user, rubro_id)
    if rubro.last_period is None and rubro.is_active:
        raise HTTPException(409, "The rubro is already running")
    rubro.last_period, rubro.is_active = None, True
    activity.record(db, user, "rubro_reopened", rubro.name, rubro.zone_id)
    db.commit()
    return _rubro_out(db, rubro)


@router.post("/rubros/{rubro_id}/end", response_model=RubroOut, dependencies=[Managers])
def end_rubro(rubro_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Stop applying the rubro from the current month on; past reports keep it."""
    rubro = db.get(Rubro, rubro_id)
    if rubro is None:
        raise HTTPException(404, "Rubro not found")
    _zone(db, user, rubro.zone_id)
    current = month_start(today_local())
    previous = _add_months(current, -1)
    if not rubro.is_active or (rubro.last_period and rubro.last_period < previous):
        raise HTTPException(409, "The rubro already ended")
    rubro.last_period = previous
    if rubro.last_period < rubro.first_period:
        rubro.is_active = False  # it never applied to any report
    activity.record(db, user, "rubro_ended", rubro.name, rubro.zone_id)
    db.commit()
    return _rubro_out(db, rubro)
