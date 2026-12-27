"""Deadline reminders. Meant to run once a day (GitHub Actions calls the jobs endpoint)."""

import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Church, Report, ReportStatus
from app.models.common import today_local
from app.services import notifications, once
from app.services.email import get_email_sender
from app.services.email_templates import compose, long_date, month_name
from app.services.parameters import deadline_for, previous_month

# Days relative to the deadline on which a reminder is sent (negative = before).
REMINDER_OFFSETS = (-3, 0, 3, 7)
logger = logging.getLogger("reminders")


def send_due_reminders(db: Session, today: date | None = None) -> dict[str, int]:
    """E-mail pastors whose report is not sent yet."""
    today = today or today_local()
    sent = skipped = 0
    # Around a deadline close to either end of a month, the report due is not last month's.
    last = previous_month(today)
    periods = (previous_month(last), last, today.replace(day=1))
    churches = db.scalars(select(Church).where(Church.is_active.is_(True))).all()
    for church, period in ((c, p) for c in churches for p in periods):
        due = deadline_for(db, church, period)
        offset = (today - due).days
        if offset not in REMINDER_OFFSETS:
            continue
        report = db.scalar(
            select(Report).where(Report.church_id == church.id, Report.period == period)
        )
        delivered = report is not None and (
            report.submitted_at is not None or report.status != ReportStatus.DRAFT
        )
        if delivered:
            skipped += 1
            continue
        late = offset > 0
        days = "1 día" if abs(offset) == 1 else f"{abs(offset)} días"
        if late:
            subject = f"Informe atrasado {days}: {church.name}"
        elif offset == 0:
            subject = f"El informe vence hoy: {church.name}"
        else:
            subject = f"El informe vence en {days}: {church.name}"
        detail = [
            f"El informe de {month_name(period)} de {church.name} todavía no se ha enviado.",
            f"Fecha límite: {long_date(due)}.",
        ]
        site = get_settings().frontend_url
        messages = [
            compose(
                pastor.email,
                subject,
                "Recordatorio de informe",
                [f"Hola {pastor.full_name},", *detail],
                button=("Ir a mis informes", site),
            )
            for pastor in notifications.pastor_users(db, church)
        ]
        if late:
            messages += [
                compose(
                    zonal.email,
                    f"[Atrasado] {subject}",
                    "Informe atrasado en la zona",
                    [f"Hola {zonal.full_name},", *detail],
                    button=("Ver los informes de la zona", f"{site}/zone"),
                )
                for zonal in notifications.zonal_users(db, church)
            ]
        for message in messages:
            # running the job twice on the same day must not repeat the e-mail
            marker = f"reminder:{church.id}:{period}:{offset}:{message.to}"
            if once.seen(db, marker):
                continue
            try:
                get_email_sender().send(message)
            except Exception:  # noqa: BLE001 - keep going; the next run retries this one
                logger.exception("reminder e-mail failed")
                continue
            once.mark(db, marker, timedelta(days=2))
            db.commit()
            sent += 1
    return {"emails": sent, "already_sent": skipped}
