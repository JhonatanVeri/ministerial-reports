import logging
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Church, PastorAssignment, Report, User, ZoneAssignment
from app.models.common import today_local
from app.services.email import get_email_sender
from app.services.email_templates import compose, month_name

logger = logging.getLogger("notifications")


def _active(model, on: date):
    return (model.start_date <= on) & or_(model.end_date.is_(None), model.end_date >= on)


def zonal_users(db: Session, church: Church) -> list[User]:
    on = today_local()
    stmt = (
        select(User)
        .join(ZoneAssignment, ZoneAssignment.user_id == User.id)
        .where(ZoneAssignment.zone_id == church.zone_id, _active(ZoneAssignment, on))
        .where(User.is_active.is_(True))
    )
    return list(db.scalars(stmt))


def pastor_users(db: Session, church: Church) -> list[User]:
    on = today_local()
    stmt = (
        select(User)
        .join(PastorAssignment, PastorAssignment.user_id == User.id)
        .where(PastorAssignment.church_id == church.id, _active(PastorAssignment, on))
        .where(User.is_active.is_(True))
    )
    return list(db.scalars(stmt))


def _send(users: list[User], subject: str, title: str, paragraphs: list[str], **extra) -> None:
    sender = get_email_sender()
    for user in users:
        try:
            sender.send(
                compose(
                    user.email,
                    subject,
                    title,
                    [f"Hola {user.full_name},", *paragraphs],
                    **extra,
                )
            )
        except Exception:  # noqa: BLE001 - e-mail problems must never block the workflow
            logger.exception("notification e-mail failed for user %s", user.id)


def notify_email_changed(db: Session, user: User, old: str, zone_id) -> None:
    """An account that changes address without its owner knowing could be taken over."""
    paragraphs = [f"El correo de ingreso de {user.full_name} cambió de {old} a {user.email}."]
    warn = "Si no lo esperabas, avisa al soporte del distrito."
    recipients = [(old, user.full_name)]
    if zone_id is not None:
        stmt = (
            select(User)
            .join(ZoneAssignment, ZoneAssignment.user_id == User.id)
            .where(ZoneAssignment.zone_id == zone_id, _active(ZoneAssignment, today_local()))
        )
        recipients += [(z.email, z.full_name) for z in db.scalars(stmt) if z.id != user.id]
    for address, name in recipients:
        try:
            get_email_sender().send(
                compose(
                    address,
                    "Cambió el correo de una cuenta",
                    "Cambió el correo de una cuenta",
                    [f"Hola {name},", *paragraphs, warn],
                )
            )
        except Exception:  # noqa: BLE001 - the change is already saved
            logger.exception("e-mail change notice failed")


def notify_zonal(db: Session, report: Report, updated: bool) -> None:
    church = db.get(Church, report.church_id)
    month = month_name(report.period)
    title = "Informe actualizado" if updated else "Informe enviado"
    verb = "actualizó" if updated else "envió"
    # The zone overview, not the report itself: it opens only after being marked as received.
    link = f"{get_settings().frontend_url}/zone"
    _send(
        zonal_users(db, church),
        f"{title}: {church.name} ({month})",
        title,
        [f"{church.name} {verb} su informe de {month}."],
        button=("Ver los informes de la zona", link),
    )


def notify_pastors(db: Session, report: Report, observation: str) -> None:
    church = db.get(Church, report.church_id)
    month = month_name(report.period)
    link = f"{get_settings().frontend_url}/reports/{report.id}"
    _send(
        pastor_users(db, church),
        f"Informe devuelto con observaciones: {church.name} ({month})",
        "Tu informe fue devuelto",
        [f"El pastor zonal devolvió el informe de {month} con esta observación:"],
        quote=observation,
        button=("Corregir el informe", link),
    )
