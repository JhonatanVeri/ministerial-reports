from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Church, PastorAssignment, Report, User, ZoneAssignment
from app.models.common import today_local
from app.services.email import EmailMessage, get_email_sender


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


def _send(users: list[User], subject: str, body: str) -> None:
    sender = get_email_sender()
    for user in users:
        try:
            sender.send(EmailMessage(to=user.email, subject=subject, body=body))
        except Exception:  # noqa: BLE001 - e-mail problems must never block the workflow
            continue


def notify_zonal(db: Session, report: Report, updated: bool) -> None:
    church = db.get(Church, report.church_id)
    month = report.period.strftime("%Y-%m")
    verb = "updated" if updated else "sent"
    link = f"{get_settings().frontend_url}/zone/reports/{report.id}"
    _send(
        zonal_users(db, church),
        f"Report {verb}: {church.name} ({month})",
        f"{church.name} {verb} its report for {month}.\n{link}\n",
    )


def notify_pastors(db: Session, report: Report, observation: str) -> None:
    church = db.get(Church, report.church_id)
    month = report.period.strftime("%Y-%m")
    link = f"{get_settings().frontend_url}/reports/{report.id}"
    _send(
        pastor_users(db, church),
        f"Report returned with observations: {church.name} ({month})",
        (
            "Your zonal pastor returned the report with this observation:\n\n"
            f"{observation}\n\n{link}\n"
        ),
    )
