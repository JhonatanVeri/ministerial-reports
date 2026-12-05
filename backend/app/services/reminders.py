"""Deadline reminders. Meant to run once a day (GitHub Actions calls the jobs endpoint)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Church, Report, ReportStatus
from app.models.common import today_local
from app.services import notifications
from app.services.email import EmailMessage, get_email_sender
from app.services.parameters import deadline_for, previous_month

# Days relative to the deadline on which a reminder is sent (negative = before).
REMINDER_OFFSETS = (-3, 0, 3, 7)


def send_due_reminders(db: Session, today: date | None = None) -> dict[str, int]:
    """E-mail pastors whose report for the previous month is not sent yet."""
    today = today or today_local()
    period = previous_month(today)
    sent = skipped = 0
    for church in db.scalars(select(Church).where(Church.is_active.is_(True))):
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
        subject = (
            f"Report overdue by {offset} days: {church.name}"
            if late
            else f"Report due {'today' if offset == 0 else f'in {-offset} days'}: {church.name}"
        )
        body = f"The report for {period:%Y-%m} is not sent yet. Due date: {due}."
        for pastor in notifications.pastor_users(db, church):
            get_email_sender().send(EmailMessage(to=pastor.email, subject=subject, body=body))
            sent += 1
        if late:
            for zonal in notifications.zonal_users(db, church):
                get_email_sender().send(
                    EmailMessage(to=zonal.email, subject=f"[Late] {subject}", body=body)
                )
                sent += 1
    return {"emails": sent, "already_sent": skipped}
