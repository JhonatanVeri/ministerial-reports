from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    AssignmentKind,
    Church,
    PastorAssignment,
    Role,
    User,
    ZoneAssignment,
)
from app.models.common import today_local


def _open_assignments(db: Session, model, **filters):
    stmt = select(model).where(or_(model.end_date.is_(None), model.end_date >= today_local()))
    for column, value in filters.items():
        stmt = stmt.where(getattr(model, column) == value)
    return list(db.scalars(stmt))


def _close(db: Session, assignment, start: date) -> None:
    """Ends it the day before `start`. One that had not run a full day by then is removed."""
    if assignment.start_date >= start:
        db.delete(assignment)
    else:
        assignment.end_date = min(start - timedelta(days=1), assignment.end_date or date.max)


def _end_now(db: Session, item) -> None:
    """Ends an assignment from this moment: one that started today never took a full day, so go."""
    today = today_local()
    if item.start_date >= today:
        db.delete(item)
    else:
        item.end_date = today - timedelta(days=1)


def end_church_assignments(db: Session, church: Church) -> None:
    """Closes every open assignment of a church (it is being deactivated). The caller commits."""
    for item in _open_assignments(db, PastorAssignment, church_id=church.id):
        _end_now(db, item)  # the pastor loses the church right away


def assign_pastor(
    db: Session,
    church: Church,
    user: User,
    kind: AssignmentKind,
    start: date | None,
    commit: bool = True,
) -> PastorAssignment:
    """Assign a pastor keeping the rule "one titular pastor per church".

    * A new titular closes every open assignment of the church (including a caretaker) and any
      other titular assignment of the same person (a pastor moves, he does not duplicate).
    * A caretaker is only allowed while the church has no active titular and replaces the previous
      caretaker. A caretaker may keep other churches (special case).
    """
    if user.role not in (Role.PASTOR, Role.ZONAL):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only pastors can be assigned to a church")
    start = start or today_local()
    current = _open_assignments(db, PastorAssignment, church_id=church.id)

    if kind == AssignmentKind.TITULAR:
        for item in current:
            _close(db, item, start)
        db.flush()
        for item in _open_assignments(db, PastorAssignment, user_id=user.id):
            if item.kind == AssignmentKind.TITULAR:
                _close(db, item, start)
    else:
        if any(item.kind == AssignmentKind.TITULAR for item in current):
            raise HTTPException(status.HTTP_409_CONFLICT, "The church already has a titular pastor")
        for item in current:
            _close(db, item, start)

    assignment = PastorAssignment(user_id=user.id, church_id=church.id, kind=kind, start_date=start)
    db.add(assignment)
    if commit:
        db.commit()
    return assignment


def assign_zonal(
    db: Session,
    zone_id,
    user: User,
    start: date | None,
    expected_end: date | None,
    commit: bool = True,
) -> ZoneAssignment:
    if user.role != Role.ZONAL:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The user is not a zonal pastor")
    start = start or today_local()
    for item in _open_assignments(db, ZoneAssignment, zone_id=zone_id):
        _close(db, item, start)
    assignment = ZoneAssignment(
        user_id=user.id, zone_id=zone_id, start_date=start, expected_end_date=expected_end
    )
    db.add(assignment)
    if commit:
        db.commit()
    return assignment


def end_zonal(db: Session, zone_id) -> list[ZoneAssignment]:
    """Closes the open zonal assignment of a zone (the zone is left without a zonal pastor)."""
    items = _open_assignments(db, ZoneAssignment, zone_id=zone_id)
    for item in items:
        _end_now(db, item)
    db.commit()
    return items


def deactivate_user(db: Session, user: User) -> None:
    """Disable the account and end its assignments; history is kept, nothing is deleted."""
    user.is_active = False
    user.session_id = None
    for model in (PastorAssignment, ZoneAssignment):
        for item in _open_assignments(db, model, user_id=user.id):
            _end_now(db, item)
    db.commit()
