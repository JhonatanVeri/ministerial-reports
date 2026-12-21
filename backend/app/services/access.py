"""Who can see or change what. All authorization rules live here."""

import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import AssignmentKind, Church, PastorAssignment, Role, User, ZoneAssignment
from app.models.common import today_local


def _active(model, on: date):
    return (model.start_date <= on) & or_(model.end_date.is_(None), model.end_date >= on)


def zonal_zone_ids(db: Session, user: User, on: date | None = None) -> set[uuid.UUID]:
    on = on or today_local()
    rows = db.scalars(
        select(ZoneAssignment.zone_id).where(
            ZoneAssignment.user_id == user.id, _active(ZoneAssignment, on)
        )
    )
    return set(rows)


def assigned_church_ids(db: Session, user: User, on: date | None = None) -> set[uuid.UUID]:
    """Churches where the user is currently titular or caretaker pastor."""
    on = on or today_local()
    rows = db.scalars(
        select(PastorAssignment.church_id)
        .join(Church, Church.id == PastorAssignment.church_id)
        .where(
            PastorAssignment.user_id == user.id,
            _active(PastorAssignment, on),
            Church.is_active.is_(True),
        )
    )
    return set(rows)


def zone_church_ids(db: Session, user: User, on: date | None = None) -> set[uuid.UUID]:
    zones = zonal_zone_ids(db, user, on)
    if not zones:
        return set()
    return set(db.scalars(select(Church.id).where(Church.zone_id.in_(zones))))


def visible_church_ids(db: Session, user: User) -> set[uuid.UUID]:
    """Churches whose reports the user may open (admins deliberately get none)."""
    if user.role == Role.ADMIN:
        return set()
    return assigned_church_ids(db, user) | zone_church_ids(db, user)


def get_church(db: Session, church_id: uuid.UUID) -> Church:
    church = db.get(Church, church_id)
    if church is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Church not found")
    return church


def ensure_can_view_church(db: Session, user: User, church_id: uuid.UUID) -> Church:
    church = get_church(db, church_id)
    if church.id not in visible_church_ids(db, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Church not found")
    return church


def ensure_can_edit_church(db: Session, user: User, church_id: uuid.UUID) -> Church:
    """Only the pastor currently assigned (titular or caretaker) edits a church's data."""
    church = get_church(db, church_id)
    if church.id not in assigned_church_ids(db, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You are not assigned to this church")
    return church


def ensure_can_read_directory(db: Session, user: User, church_id: uuid.UUID) -> Church:
    """The church's pastor, or the zonal pastor of its zone, may read the people directory."""
    church = get_church(db, church_id)
    if church.id in assigned_church_ids(db, user):
        return church
    if user.role == Role.ZONAL and church.id in zone_church_ids(db, user):
        return church
    raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot read this church's directory")


def ensure_can_manage_zone(db: Session, user: User, zone_id: uuid.UUID) -> None:
    if user.role == Role.ADMIN:
        return
    if user.role == Role.ZONAL and zone_id in zonal_zone_ids(db, user):
        return
    raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot manage this zone")


def ensure_not_titular_elsewhere(db: Session, zonal: User, target: User) -> None:
    """A zonal pastor cannot move someone who is titular pastor in a zone they do not manage."""
    today = today_local()
    zones = set(
        db.scalars(
            select(Church.zone_id)
            .join(PastorAssignment, PastorAssignment.church_id == Church.id)
            .where(
                PastorAssignment.user_id == target.id,
                PastorAssignment.kind == AssignmentKind.TITULAR,
                or_(PastorAssignment.end_date.is_(None), PastorAssignment.end_date >= today),
            )
        )
    )
    if zones - zonal_zone_ids(db, zonal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That pastor belongs to another zone")
