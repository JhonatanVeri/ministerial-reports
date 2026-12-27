import logging
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, require_notice, require_roles
from app.core.crypto import encrypt
from app.models import (
    AssignmentKind,
    Church,
    DirectoryEntry,
    PastorAssignment,
    ReportDonor,
    Role,
    User,
    Zone,
    ZoneAssignment,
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
    UserEdit,
    ZonalAssignmentIn,
    ZoneDriveIn,
    ZoneDriveOut,
    ZoneIn,
    ZoneOut,
    ZonePastorOut,
)
from app.services import access, activity, assignments, exports, notifications, throttle
from app.services.invitations import send_invitation

router = APIRouter(tags=["organization"])
logger = logging.getLogger("org")
AdminOnly = Depends(require_roles(Role.ADMIN))
ZonalOnly = Depends(require_roles(Role.ZONAL))
AdminOrZonal = Depends(require_roles(Role.ADMIN, Role.ZONAL))
PastorOrZonal = Depends(require_roles(Role.PASTOR, Role.ZONAL))
Notice = Depends(require_notice)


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
def list_zones(db: DbSession, user: CurrentUser) -> list[ZoneOut]:
    stmt = select(Zone).order_by(Zone.name)
    if user.role == Role.ZONAL:
        stmt = stmt.where(Zone.id.in_(access.zonal_zone_ids(db, user)))
    today = today_local()
    leaders = {
        zone_id: (person, until)
        for zone_id, person, until in db.execute(
            select(ZoneAssignment.zone_id, User, ZoneAssignment.expected_end_date)
            .join(User, User.id == ZoneAssignment.user_id)
            .where(
                ZoneAssignment.start_date <= today,
                or_(ZoneAssignment.end_date.is_(None), ZoneAssignment.end_date >= today),
            )
        )
    }
    result = []
    for zone in db.scalars(stmt):
        out = ZoneOut.model_validate(zone)
        if zone.id in leaders:
            person, until = leaders[zone.id]
            out.zonal_id, out.zonal_name, out.zonal_until = person.id, person.full_name, until
        result.append(out)
    return result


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


def _zone_or_404(db, zone_id: uuid.UUID) -> Zone:
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(404, "Zone not found")
    return zone


@router.post("/zones/{zone_id}/deactivate", response_model=ZoneOut, dependencies=[AdminOnly])
def deactivate_zone(zone_id: uuid.UUID, db: DbSession, actor: CurrentUser) -> Zone:
    """Only a zone with no active church; its history stays. Zones are never deleted."""
    zone = _zone_or_404(db, zone_id)
    if db.scalar(
        select(Church.id).where(Church.zone_id == zone.id, Church.is_active.is_(True)).limit(1)
    ):
        raise _conflict("Deactivate the churches of the zone first")
    zone.is_active = False
    activity.record(db, actor, "zone_deactivated", zone.name, zone.id)
    db.commit()
    return zone


@router.post("/zones/{zone_id}/reactivate", response_model=ZoneOut, dependencies=[AdminOnly])
def reactivate_zone(zone_id: uuid.UUID, db: DbSession, actor: CurrentUser) -> Zone:
    zone = _zone_or_404(db, zone_id)
    zone.is_active = True
    activity.record(db, actor, "zone_reactivated", zone.name, zone.id)
    db.commit()
    return zone


@router.post("/zones/{zone_id}/zonal/end", response_model=ZoneOut, dependencies=[AdminOnly])
def end_zonal_pastor(zone_id: uuid.UUID, db: DbSession, actor: CurrentUser) -> Zone:
    """The zonal pastor's term ends now; the zone waits for the next one."""
    zone = _zone_or_404(db, zone_id)
    leader = db.scalar(
        select(User.full_name)
        .join(ZoneAssignment, ZoneAssignment.user_id == User.id)
        .where(
            ZoneAssignment.zone_id == zone_id,
            or_(ZoneAssignment.end_date.is_(None), ZoneAssignment.end_date >= today_local()),
        )
    )
    if leader is None:
        raise _conflict("The zone has no zonal pastor right now")
    activity.record(db, actor, "zonal_ended", f"{leader} · {zone.name}", zone.id)
    assignments.end_zonal(db, zone_id)
    return zone


@router.post("/zones/{zone_id}/zonal", response_model=UserOut, dependencies=[AdminOnly])
def set_zonal_pastor(
    zone_id: uuid.UUID, payload: ZonalAssignmentIn, db: DbSession, actor: CurrentUser
) -> User:
    if not _zone_or_404(db, zone_id).is_active:
        raise _conflict("The zone is inactive; reactivate it first")
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if not user.is_active:
        raise _conflict("That account is deactivated; reactivate it first")
    activity.record(db, actor, "zonal_assigned", user.full_name, zone_id)
    assignments.assign_zonal(db, zone_id, user, payload.start_date, payload.expected_end_date)
    return user


@router.put("/zones/{zone_id}/drive", response_model=ZoneDriveOut, dependencies=[AdminOnly])
def set_zone_drive(
    zone_id: uuid.UUID, payload: ZoneDriveIn, db: DbSession, user: CurrentUser
) -> ZoneDriveOut:
    """Connect the zone's Google Drive account for the receipt archive (token kept encrypted).

    The administrator sets this up (it is a technical task); the zonal pastor only sees whether it
    is connected. The Drive belongs to the district account, which then holds the receipts.
    """
    access.ensure_can_manage_zone(db, user, zone_id)
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(404, "Zone not found")
    zone.drive_refresh_token = encrypt(payload.refresh_token.strip())
    zone.drive_folder_id = payload.folder_id.strip()
    activity.record(db, user, "drive_connected", zone.name, zone.id)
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
    if not _zone_or_404(db, payload.zone_id).is_active:
        raise _conflict("The zone is inactive; reactivate it first")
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
    if payload.is_active and not _zone_or_404(db, church.zone_id).is_active:
        raise _conflict("The zone is inactive; reactivate it first")
    old = church.name
    church.name, church.place = payload.name, payload.place
    try:
        activity.record(db, user, "church_edited", f"{old} → {church.name}", church.zone_id)
        if payload.is_active is not None and payload.is_active != church.is_active:
            church.is_active = payload.is_active
            if not church.is_active:
                assignments.end_church_assignments(db, church)
            action = "church_reactivated" if church.is_active else "church_deactivated"
            activity.record(db, user, action, church.name, church.zone_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("A church with that name already exists in the zone") from None
    return church


@router.get("/churches", response_model=list[ChurchOut])
def list_churches(
    db: DbSession, user: CurrentUser, mine: bool = False, include_inactive: bool = False
) -> list[Church]:
    """Visible churches; with `mine`, only those where the user is the assigned pastor."""
    stmt = select(Church).order_by(Church.name)
    if not include_inactive:
        stmt = stmt.where(Church.is_active.is_(True))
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
    if not church.is_active:
        raise _conflict("The church is inactive; reactivate it first")
    target = db.get(User, payload.user_id)
    if target is not None and not target.is_active:
        raise _conflict("That account is deactivated; reactivate it first")
    if target is None:
        raise HTTPException(404, "User not found")
    if user.role == Role.ZONAL:
        # Assigning makes the person manageable, and a new titular post closes the previous one.
        access.ensure_not_serving_elsewhere(db, user, target)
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
        if not church.is_active:
            raise _conflict("The church is inactive; reactivate it first")
    elif payload.role == Role.ZONAL:
        if payload.zone_id is None:
            raise HTTPException(400, "zone_id is required for zonal pastors")
        zone_id = payload.zone_id
        access.ensure_can_manage_zone(db, user, zone_id)
        if not _zone_or_404(db, zone_id).is_active:
            raise _conflict("The zone is inactive; reactivate it first")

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
    except IntegrityError:
        db.rollback()
        raise _conflict("That email is already registered") from None

    # account and assignment are saved together, or neither
    try:
        if church is not None:
            assignments.assign_pastor(
                db, church, new_user, payload.kind, payload.start_date, commit=False
            )
        if zone_id is not None:
            assignments.assign_zonal(
                db,
                zone_id,
                new_user,
                payload.start_date,
                payload.expected_end_date,
                commit=False,
            )
    except HTTPException:
        db.rollback()
        raise
    db.commit()
    _invite(new_user)
    return new_user


def _invite(account: User) -> None:
    """The account is already saved: say the e-mail failed instead of failing the request."""
    try:
        send_invitation(account)
    except Exception:  # noqa: BLE001
        logger.exception("invitation e-mail failed")
        account.invitation_sent = False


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


def _manages(db, zonal: User, target: User) -> uuid.UUID | None:
    """Zone of the zonal pastor that `target` (a pastor) belongs to, or None.

    A pastor belongs to the zone of the church they are titular of now (without one, to every
    zone where they are caretaker); one who serves nowhere, to the zones where they served before.
    """
    if target.role != Role.PASTOR:
        return None
    zones = access.zonal_zone_ids(db, zonal)
    rows = db.execute(
        select(Church.zone_id, PastorAssignment.end_date, PastorAssignment.kind)
        .join(PastorAssignment, PastorAssignment.church_id == Church.id)
        .where(PastorAssignment.user_id == target.id)
    ).all()
    today = today_local()
    current = [(zone, kind) for zone, end, kind in rows if end is None or end >= today]
    deciding = [zone for zone, kind in current if kind == AssignmentKind.TITULAR]
    serving = deciding or [zone for zone, _ in current]
    if serving:
        # Every one of them: serving also in a foreign zone is not enough to take the account.
        return serving[0] if set(serving) <= zones else None
    return next((zone for zone, _, _ in rows if zone in zones), None)


def _target_for(db, user: User, user_id: uuid.UUID) -> tuple[User, uuid.UUID | None]:
    """The account to manage and the zone to log it under; 404 when the caller may not touch it."""
    target = db.get(User, user_id)
    missing = HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if target is None:
        raise missing
    if user.role == Role.ZONAL:
        zone_id = _manages(db, user, target)
        if zone_id is None:
            raise missing
        return target, zone_id
    if target.role == Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Administrators edit their own profile")
    return target, None


@router.patch("/users/{user_id}", response_model=UserOut, dependencies=[AdminOrZonal])
def edit_user(user_id: uuid.UUID, payload: UserEdit, db: DbSession, user: CurrentUser) -> User:
    """Name, phone and e-mail of another person (the e-mail only while the account is unused)."""
    target, zone_id = _target_for(db, user, user_id)
    email = payload.email.lower()
    pending = target.password_hash is None
    changes_email = email != target.email
    if changes_email and user.role != Role.ADMIN and not pending:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "The e-mail of an account already in use can only be changed by support",
        )
    old = target.email
    target.full_name, target.phone = payload.full_name, payload.phone
    if changes_email:
        target.email = email
        if not pending:
            target.session_id = None  # whoever was signed in with the old address is signed out
    try:
        activity.record(db, user, "user_edited", f"{old} → {target.email}", zone_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("That email is already registered") from None
    if changes_email and not pending:
        notifications.notify_email_changed(db, target, old, zone_id)
    if changes_email and pending and target.is_active:
        _invite(target)  # the old invitation went to the wrong address
    return target


@router.post("/users/{user_id}/reactivate", response_model=UserOut, dependencies=[AdminOrZonal])
def reactivate_user(user_id: uuid.UUID, db: DbSession, user: CurrentUser) -> User:
    """Turns a deactivated account back on. Assignments are not restored: assign it again."""
    target, zone_id = _target_for(db, user, user_id)
    if target.is_active:
        raise _conflict("That account is already active")
    target.is_active = True
    activity.record(db, user, "user_reactivated", target.email, zone_id)
    db.commit()
    if target.password_hash is None:
        _invite(target)
    return target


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
def list_zone_pastors(zone_id: uuid.UUID, db: DbSession, user: CurrentUser, inactive: bool = False):
    """Who serves each church of the zone, plus pastors of the zone with no church right now.

    With `inactive`, pastors whose account was deactivated are listed too (to reactivate them).
    """
    access.ensure_can_manage_zone(db, user, zone_id)
    today = today_local()
    open_now = or_(PastorAssignment.end_date.is_(None), PastorAssignment.end_date >= today)

    def out(person: User, church_name: str, kind) -> ZonePastorOut:
        return ZonePastorOut(
            user_id=person.id,
            full_name=person.full_name,
            email=person.email,
            phone=person.phone,
            church_name=church_name,
            kind=kind,
            pending_invitation=person.password_hash is None,
            is_active=person.is_active,
        )

    rows = db.execute(
        select(User, PastorAssignment.kind, Church.name)
        .join(PastorAssignment, PastorAssignment.user_id == User.id)
        .join(Church, Church.id == PastorAssignment.church_id)
        .where(Church.zone_id == zone_id, Church.is_active.is_(True), User.is_active, open_now)
        .order_by(User.full_name, Church.name)
    )
    result = [out(person, church_name, kind) for person, kind, church_name in rows]

    serving = set(
        db.scalars(
            select(PastorAssignment.user_id)
            .join(User, User.id == PastorAssignment.user_id)
            .join(Church, Church.id == PastorAssignment.church_id)
            .where(User.is_active, Church.is_active.is_(True), open_now)
        )
    )
    former = db.execute(
        select(User, Church.name, PastorAssignment.end_date)
        .join(PastorAssignment, PastorAssignment.user_id == User.id)
        .join(Church, Church.id == PastorAssignment.church_id)
        .where(Church.zone_id == zone_id, User.role == Role.PASTOR)
    ).all()
    last: dict[uuid.UUID, tuple[User, str, date]] = {}
    for person, church_name, end in former:
        end = end or date.max
        if person.id not in serving and (person.id not in last or end > last[person.id][2]):
            last[person.id] = (person, church_name, end)
    for person, church_name, _ in sorted(last.values(), key=lambda row: row[0].full_name):
        if person.is_active:
            result.append(out(person, "", None))
        elif inactive:
            result.append(out(person, church_name, None))
    return result


@router.post("/users/{user_id}/deactivate", response_model=UserOut, dependencies=[AdminOrZonal])
def deactivate_user(user_id: uuid.UUID, db: DbSession, user: CurrentUser) -> User:
    if user.role == Role.ADMIN:
        target = db.get(User, user_id)
        if target is None:
            raise HTTPException(404, "User not found")
        if target.role == Role.ADMIN:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Administrators cannot be deactivated here"
            )
        zone_id = None
    else:
        target, zone_id = _target_for(db, user, user_id)
    activity.record(db, user, "user_deactivated", target.email, zone_id)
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
    throttle.clear_email(db, target.email)
    db.commit()
    return target


# ---------- church directory (people known to ONE church) ----------
@router.delete(
    "/churches/{church_id}/directory/{entry_id}",
    status_code=204,
    dependencies=[PastorOrZonal, Notice],
)
def delete_directory_entry(
    church_id: uuid.UUID, entry_id: uuid.UUID, db: DbSession, user: CurrentUser
) -> None:
    """Erase a person from the directory (Ley 1581). Reports already made keep what they say."""
    church = access.ensure_can_edit_church(db, user, church_id)
    entry = db.get(DirectoryEntry, entry_id)
    if entry is None or entry.church_id != church_id:
        raise HTTPException(404, "Entry not found")
    db.execute(
        update(ReportDonor).where(ReportDonor.directory_id == entry_id).values(directory_id=None)
    )
    db.delete(entry)
    activity.record(db, user, "person_deleted", church.name, church.zone_id)
    db.commit()


@router.get(
    "/churches/{church_id}/directory",
    response_model=list[DirectoryOut],
    dependencies=[PastorOrZonal, Notice],
)
def list_directory(church_id: uuid.UUID, db: DbSession, user: CurrentUser):
    access.ensure_can_read_directory(db, user, church_id)
    stmt = select(DirectoryEntry).where(DirectoryEntry.church_id == church_id)
    return list(db.scalars(stmt.order_by(DirectoryEntry.full_name)))


@router.get("/churches/{church_id}/directory/export", dependencies=[PastorOrZonal, Notice])
def export_directory(church_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Response:
    church = access.ensure_can_read_directory(db, user, church_id)
    people = db.scalars(
        select(DirectoryEntry)
        .where(DirectoryEntry.church_id == church_id)
        .order_by(DirectoryEntry.full_name)
    ).all()
    slug = "".join(c if c.isalnum() else "-" for c in church.name.lower()).strip("-")
    return Response(
        exports.build_directory_xlsx(church.name, list(people)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="directorio-{slug}.xlsx"'},
    )


@router.post(
    "/churches/{church_id}/directory",
    response_model=DirectoryOut,
    status_code=201,
    dependencies=[PastorOrZonal, Notice],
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
    dependencies=[PastorOrZonal, Notice],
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
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("That document is already in this church's directory") from None
    return entry
