import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.crypto import encrypt
from app.models import (
    AssignmentKind,
    Church,
    DirectoryEntry,
    PastorAssignment,
    Role,
    User,
    Zone,
)
from app.models.common import today_local, utcnow
from app.schemas.auth import AccountOut, UserOut
from app.schemas.org import (
    AssignmentIn,
    AssignmentOut,
    ChurchEdit,
    ChurchIn,
    ChurchOut,
    DirectoryIn,
    DirectoryOut,
    UserCreate,
    ZonalAssignmentIn,
    ZoneDriveIn,
    ZoneDriveOut,
    ZoneIn,
    ZoneOut,
    ZonePastorOut,
)
from app.services import access, activity, assignments
from app.services.invitations import send_invitation

router = APIRouter(tags=["organization"])
AdminOnly = Depends(require_roles(Role.ADMIN))
ZonalOnly = Depends(require_roles(Role.ZONAL))
AdminOrZonal = Depends(require_roles(Role.ADMIN, Role.ZONAL))
PastorOrZonal = Depends(require_roles(Role.PASTOR, Role.ZONAL))


def _conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


# ---------- zones ----------
@router.post("/zones", response_model=ZoneOut, status_code=201, dependencies=[AdminOnly])
def create_zone(payload: ZoneIn, db: DbSession, user: CurrentUser) -> Zone:
    zone = Zone(name=payload.name)
    db.add(zone)
    try:
        db.flush()
        activity.record(db, user, "zone_created", zone.name, zone.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("A zone with that name already exists") from None
    return zone


@router.get("/zones", response_model=list[ZoneOut], dependencies=[AdminOrZonal])
def list_zones(db: DbSession, user: CurrentUser) -> list[Zone]:
    stmt = select(Zone).order_by(Zone.name)
    if user.role == Role.ZONAL:
        stmt = stmt.where(Zone.id.in_(access.zonal_zone_ids(db, user)))
    return list(db.scalars(stmt))


@router.patch("/zones/{zone_id}", response_model=ZoneOut, dependencies=[AdminOrZonal])
def rename_zone(zone_id: uuid.UUID, payload: ZoneIn, db: DbSession, user: CurrentUser) -> Zone:
    access.ensure_can_manage_zone(db, user, zone_id)
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zone not found")
    old = zone.name
    zone.name = payload.name
    try:
        activity.record(db, user, "zone_renamed", f"{old} → {zone.name}", zone.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("A zone with that name already exists") from None
    return zone


@router.post("/zones/{zone_id}/zonal", response_model=UserOut, dependencies=[AdminOnly])
def set_zonal_pastor(
    zone_id: uuid.UUID, payload: ZonalAssignmentIn, db: DbSession, actor: CurrentUser
) -> User:
    if db.get(Zone, zone_id) is None:
        raise HTTPException(404, "Zone not found")
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    activity.record(db, actor, "zonal_assigned", user.full_name, zone_id)
    assignments.assign_zonal(db, zone_id, user, payload.start_date, payload.expected_end_date)
    return user


@router.put("/zones/{zone_id}/drive", response_model=ZoneDriveOut, dependencies=[ZonalOnly])
def set_zone_drive(
    zone_id: uuid.UUID, payload: ZoneDriveIn, db: DbSession, user: CurrentUser
) -> ZoneDriveOut:
    """Connect the zone's Google Drive account for the receipt archive (token kept encrypted).

    Zonal pastors only: whoever owns that Drive receives receipts and backups, and the
    administrator must never see report data.
    """
    access.ensure_can_manage_zone(db, user, zone_id)
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(404, "Zone not found")
    zone.drive_refresh_token = encrypt(payload.refresh_token.strip())
    zone.drive_folder_id = payload.folder_id.strip()
    db.commit()
    return ZoneDriveOut(configured=True, folder_id=zone.drive_folder_id)


@router.get("/zones/{zone_id}/drive", response_model=ZoneDriveOut, dependencies=[AdminOrZonal])
def get_zone_drive(zone_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ZoneDriveOut:
    access.ensure_can_manage_zone(db, user, zone_id)
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(404, "Zone not found")
    return ZoneDriveOut(configured=bool(zone.drive_refresh_token), folder_id=zone.drive_folder_id)


# ---------- churches ----------
@router.post("/churches", response_model=ChurchOut, status_code=201, dependencies=[AdminOrZonal])
def create_church(payload: ChurchIn, db: DbSession, user: CurrentUser) -> Church:
    access.ensure_can_manage_zone(db, user, payload.zone_id)
    church = Church(zone_id=payload.zone_id, name=payload.name, place=payload.place)
    db.add(church)
    try:
        db.flush()
        activity.record(db, user, "church_created", church.name, church.zone_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("A church with that name already exists in the zone") from None
    return church


@router.patch("/churches/{church_id}", response_model=ChurchOut, dependencies=[AdminOrZonal])
def edit_church(
    church_id: uuid.UUID, payload: ChurchEdit, db: DbSession, user: CurrentUser
) -> Church:
    church = access.get_church(db, church_id)
    access.ensure_can_manage_zone(db, user, church.zone_id)
    old = church.name
    church.name, church.place = payload.name, payload.place
    try:
        activity.record(db, user, "church_edited", f"{old} → {church.name}", church.zone_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("A church with that name already exists in the zone") from None
    return church


@router.get("/churches", response_model=list[ChurchOut])
def list_churches(db: DbSession, user: CurrentUser, mine: bool = False) -> list[Church]:
    """Visible churches; with `mine`, only those where the user is the assigned pastor."""
    stmt = select(Church).order_by(Church.name)
    if mine:
        stmt = stmt.where(Church.id.in_(access.assigned_church_ids(db, user)))
    elif user.role != Role.ADMIN:
        stmt = stmt.where(Church.id.in_(access.visible_church_ids(db, user)))
    return list(db.scalars(stmt))


@router.post(
    "/churches/{church_id}/assignments",
    response_model=AssignmentOut,
    status_code=201,
    dependencies=[AdminOrZonal],
)
def assign_pastor(church_id: uuid.UUID, payload: AssignmentIn, db: DbSession, user: CurrentUser):
    church = access.get_church(db, church_id)
    access.ensure_can_manage_zone(db, user, church.zone_id)
    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if user.role == Role.ZONAL and payload.kind == AssignmentKind.TITULAR:
        # A new titular assignment closes the person's previous one, wherever it is.
        access.ensure_not_titular_elsewhere(db, user, target)
    activity.record(
        db, user, "pastor_assigned", f"{target.full_name} · {church.name}", church.zone_id
    )
    return assignments.assign_pastor(db, church, target, payload.kind, payload.start_date)


# ---------- users ----------
@router.post("/users", response_model=UserOut, status_code=201, dependencies=[AdminOrZonal])
def create_user(payload: UserCreate, db: DbSession, user: CurrentUser) -> User:
    if user.role == Role.ZONAL and payload.role != Role.PASTOR:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Zonal pastors can only create pastors")
    church = zone_id = None
    if payload.role == Role.PASTOR:
        if payload.church_id is None:
            raise HTTPException(400, "church_id is required for pastors")
        church = access.get_church(db, payload.church_id)
        access.ensure_can_manage_zone(db, user, church.zone_id)
    elif payload.role == Role.ZONAL:
        if payload.zone_id is None:
            raise HTTPException(400, "zone_id is required for zonal pastors")
        zone_id = payload.zone_id
        access.ensure_can_manage_zone(db, user, zone_id)

    new_user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        phone=payload.phone,
        role=payload.role,
    )
    db.add(new_user)
    try:
        db.flush()
        activity.record(
            db,
            user,
            "user_invited",
            f"{new_user.full_name} · {new_user.email}",
            church.zone_id if church is not None else zone_id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("That email is already registered") from None

    if church is not None:
        assignments.assign_pastor(db, church, new_user, payload.kind, payload.start_date)
    if zone_id is not None:
        assignments.assign_zonal(
            db, zone_id, new_user, payload.start_date, payload.expected_end_date
        )
    send_invitation(new_user)
    return new_user


def _zone_of_pastor(db, zonal: User, target: User) -> uuid.UUID | None:
    """The zonal pastor's zone where `target` currently serves, if any."""
    return db.scalar(
        select(Church.zone_id)
        .join(PastorAssignment, PastorAssignment.church_id == Church.id)
        .where(
            PastorAssignment.user_id == target.id,
            or_(PastorAssignment.end_date.is_(None), PastorAssignment.end_date >= today_local()),
            Church.zone_id.in_(access.zonal_zone_ids(db, zonal)),
        )
    )


@router.post("/users/{user_id}/resend-invitation", status_code=202, dependencies=[AdminOrZonal])
def resend_invitation(user_id: uuid.UUID, db: DbSession, user: CurrentUser) -> dict[str, str]:
    missing = HTTPException(404, "No pending invitation for that user")
    target = db.get(User, user_id)
    if target is None or not target.is_active or target.password_hash is not None:
        raise missing
    zone_id = None
    if user.role == Role.ZONAL:
        zone_id = _zone_of_pastor(db, user, target)
        if zone_id is None:
            raise missing
    send_invitation(target)
    activity.record(db, user, "invitation_resent", target.email, zone_id)
    db.commit()
    return {"detail": "Invitation sent"}


@router.get(
    "/zones/{zone_id}/pastors", response_model=list[ZonePastorOut], dependencies=[ZonalOnly]
)
def list_zone_pastors(zone_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """Who currently serves each church of the zone (contact data only)."""
    access.ensure_can_manage_zone(db, user, zone_id)
    rows = db.execute(
        select(User, PastorAssignment.kind, Church.name)
        .join(PastorAssignment, PastorAssignment.user_id == User.id)
        .join(Church, Church.id == PastorAssignment.church_id)
        .where(
            Church.zone_id == zone_id,
            User.is_active,
            or_(PastorAssignment.end_date.is_(None), PastorAssignment.end_date >= today_local()),
        )
        .order_by(User.full_name, Church.name)
    )
    return [
        ZonePastorOut(
            user_id=person.id,
            full_name=person.full_name,
            email=person.email,
            phone=person.phone,
            church_name=church_name,
            kind=kind,
            pending_invitation=person.password_hash is None,
        )
        for person, kind, church_name in rows
    ]


@router.post("/users/{user_id}/deactivate", response_model=UserOut, dependencies=[AdminOnly])
def deactivate_user(user_id: uuid.UUID, db: DbSession, user: CurrentUser) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.role == Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Administrators cannot be deactivated here")
    activity.record(db, user, "user_deactivated", target.email)
    assignments.deactivate_user(db, target)
    return target


# ---------- support actions (administrator only; no access to reports) ----------
@router.get("/users", response_model=list[AccountOut], dependencies=[AdminOnly])
def list_accounts(db: DbSession) -> list[AccountOut]:
    now = utcnow()
    users = db.scalars(select(User).where(User.role != Role.ADMIN).order_by(User.full_name)).all()
    return [
        AccountOut.model_validate(u).model_copy(
            update={
                "pending_invitation": u.password_hash is None,
                "is_locked": bool(
                    u.locked_until
                    and u.locked_until.replace(tzinfo=None) > now.replace(tzinfo=None)
                ),
            }
        )
        for u in users
    ]


@router.post("/users/{user_id}/unlock", response_model=UserOut, dependencies=[AdminOnly])
def unlock_user(user_id: uuid.UUID, db: DbSession, user: CurrentUser) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    activity.record(db, user, "user_unlocked", target.email)
    target.failed_logins = 0
    target.locked_until = None
    db.commit()
    return target


@router.post("/users/{user_id}/reset-2fa", response_model=UserOut, dependencies=[AdminOnly])
def reset_two_factor(user_id: uuid.UUID, db: DbSession, user: CurrentUser) -> User:
    """For a user who lost the phone and the recovery codes: they enrol again after logging in."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    activity.record(db, user, "two_factor_reset", target.email)
    target.totp_secret = None
    target.totp_enabled = False
    target.recovery_code_hashes = None
    db.commit()
    return target


# ---------- church directory (people known to ONE church) ----------
@router.get(
    "/churches/{church_id}/directory",
    response_model=list[DirectoryOut],
    dependencies=[PastorOrZonal],
)
def list_directory(church_id: uuid.UUID, db: DbSession, user: CurrentUser):
    access.ensure_can_edit_church(db, user, church_id)
    stmt = select(DirectoryEntry).where(DirectoryEntry.church_id == church_id)
    return list(db.scalars(stmt.order_by(DirectoryEntry.full_name)))


@router.post(
    "/churches/{church_id}/directory",
    response_model=DirectoryOut,
    status_code=201,
    dependencies=[PastorOrZonal],
)
def add_directory_entry(
    church_id: uuid.UUID, payload: DirectoryIn, db: DbSession, user: CurrentUser
):
    access.ensure_can_edit_church(db, user, church_id)
    entry = DirectoryEntry(church_id=church_id, **payload.model_dump())
    db.add(entry)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("That document is already in this church's directory") from None
    return entry


@router.patch(
    "/churches/{church_id}/directory/{entry_id}",
    response_model=DirectoryOut,
    dependencies=[PastorOrZonal],
)
def update_directory_entry(
    church_id: uuid.UUID,
    entry_id: uuid.UUID,
    payload: DirectoryIn,
    db: DbSession,
    user: CurrentUser,
):
    access.ensure_can_edit_church(db, user, church_id)
    entry = db.get(DirectoryEntry, entry_id)
    if entry is None or entry.church_id != church_id:
        raise HTTPException(404, "Entry not found")
    for field, value in payload.model_dump().items():
        setattr(entry, field, value)
    db.commit()
    return entry
