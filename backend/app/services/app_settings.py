"""System-wide settings kept in the database so the administrator can change them in the app."""

from sqlalchemy.orm import Session

from app.models import Role
from app.models.appsetting import AppSetting

TWO_FACTOR = "two_factor_roles"
LAST_BACKUP = "last_backup"


def two_factor_roles(db: Session) -> set[Role]:
    """Roles that must type a code e-mailed to them after the password."""
    row = db.get(AppSetting, TWO_FACTOR)
    names = row.value.get("roles", []) if row else []
    return {Role(name) for name in names if name in Role._value2member_map_}


def set_two_factor_roles(db: Session, roles: set[Role]) -> None:
    value = {"roles": sorted(role.value for role in roles)}
    row = db.get(AppSetting, TWO_FACTOR)
    if row is None:
        db.add(AppSetting(key=TWO_FACTOR, value=value))
    else:
        row.value = value
    db.commit()


def record_backup(db: Session, file: str, rows: int) -> None:
    """Remember when the last backup reached Drive, so the administrator can see it went well."""
    from app.models.common import utcnow

    value = {"at": utcnow().isoformat(), "file": file, "rows": rows}
    row = db.get(AppSetting, LAST_BACKUP)
    if row is None:
        db.add(AppSetting(key=LAST_BACKUP, value=value))
    else:
        row.value = value
    db.commit()


def last_backup(db: Session) -> dict | None:
    row = db.get(AppSetting, LAST_BACKUP)
    return row.value if row else None
