"""Health of the services the app depends on, for the administrator. No secrets are returned."""

import logging
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.models import Role
from app.models.common import as_utc
from app.services import activity, app_settings
from app.services.email import get_email_sender
from app.services.email_templates import compose
from app.services.storage import get_storage

router = APIRouter(
    prefix="/system", tags=["system"], dependencies=[Depends(require_roles(Role.ADMIN))]
)
logger = logging.getLogger("system")


class Check(BaseModel):
    name: str
    ok: bool
    detail: str


def _database(db) -> Check:
    try:
        db.execute(text("select 1"))
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        logger.exception("database check failed")
        return Check(name="Base de datos", ok=False, detail="No responde")
    return Check(name="Base de datos", ok=True, detail="Responde")


def _email() -> Check:
    settings = get_settings()
    configured = {
        "smtp": bool(settings.smtp_user and settings.smtp_password),
        "resend": bool(settings.resend_api_key),
    }.get(settings.email_backend, False)
    detail = "Configurado" if configured else "Sin configurar: los correos no salen"
    return Check(name="Correo", ok=configured, detail=detail)


def _files() -> Check:
    name = "Archivos (comprobantes y fotos)"
    if get_settings().storage_backend != "cloudinary":
        return Check(name=name, ok=False, detail="Sin configurar: los archivos se pierden")
    try:
        get_storage().ping()
    except Exception:  # noqa: BLE001
        logger.exception("storage check failed")
        return Check(name=name, ok=False, detail="Cloudinary no responde")
    return Check(name=name, ok=True, detail="Cloudinary responde")


def _secret_key() -> Check:
    name = "Clave de seguridad"
    if len(get_settings().secret_key) < 32:
        detail = "SECRET_KEY es corta: usa al menos 32 caracteres en Vercel"
        return Check(name=name, ok=False, detail=detail)
    return Check(name=name, ok=True, detail="Longitud suficiente")


def _backup(db) -> Check:
    from datetime import UTC, datetime

    name = "Copia de seguridad"
    last = app_settings.last_backup(db)
    if not last:
        return Check(
            name=name, ok=False, detail="Aún no hay copias: revisa Google Drive y las tareas"
        )
    moment = datetime.fromisoformat(last["at"])
    moment = as_utc(moment)
    days = (datetime.now(UTC) - moment).days
    when = moment.astimezone(ZoneInfo("America/Bogota")).strftime("%d/%m/%Y %H:%M")
    if days >= 2:
        return Check(
            name=name,
            ok=False,
            detail=f"La última fue hace {days} días ({when}): revisa las tareas",
        )
    return Check(name=name, ok=True, detail=f"Última: {when}")


@router.get("/status", response_model=list[Check])
def system_status(db: DbSession) -> list[Check]:
    return [_database(db), _email(), _files(), _secret_key(), _backup(db)]


@router.post("/test-email", status_code=202)
def test_email(user: CurrentUser) -> dict[str, str]:
    """Send a message to the administrator's own address."""
    message = compose(
        user.email,
        "Correo de prueba",
        "Correo de prueba",
        [f"Hola {user.full_name}:", "Si lees este mensaje, el envío de correos funciona."],
    )
    try:
        get_email_sender().send(message)
    except Exception:  # noqa: BLE001 - the reason goes to the server log, not to the browser
        logger.exception("test e-mail failed")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The e-mail could not be sent") from None
    return {"detail": f"Sent to {user.email}"}


class SecurityPolicy(BaseModel):
    """Who has to type the code e-mailed to them after the password, by role."""

    admin: bool = False
    zonal: bool = False
    pastor: bool = False


@router.get("/security", response_model=SecurityPolicy)
def get_security_policy(db: DbSession) -> SecurityPolicy:
    roles = app_settings.two_factor_roles(db)
    return SecurityPolicy(
        admin=Role.ADMIN in roles, zonal=Role.ZONAL in roles, pastor=Role.PASTOR in roles
    )


@router.put("/security", response_model=SecurityPolicy)
def set_security_policy(
    payload: SecurityPolicy, db: DbSession, user: CurrentUser
) -> SecurityPolicy:
    chosen = {
        role
        for role, on in zip(
            (Role.ADMIN, Role.ZONAL, Role.PASTOR),
            (payload.admin, payload.zonal, payload.pastor),
            strict=True,
        )
        if on
    }
    app_settings.set_two_factor_roles(db, chosen)
    names = ", ".join(sorted(role.value for role in chosen)) or "nadie"
    activity.record(db, user, "security_policy", names)
    db.commit()
    return payload
