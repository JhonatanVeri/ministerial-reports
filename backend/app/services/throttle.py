"""Sign-in rate limit that also covers e-mails that do not exist.

Counters live in the database (the API runs on serverless instances that share no memory).
An unknown e-mail is locked after the same number of failures as a real account (which keeps its own
lock), so the limit does not reveal which accounts exist. Each address has a looser limit too.
"""

import hashlib
from datetime import timedelta

from fastapi import Request
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import LoginThrottle
from app.models.common import utcnow


def keys_for(request: Request, email: str) -> list[tuple[str, int]]:
    """(key, allowed failures) for the e-mail and for the caller's address."""
    settings = get_settings()
    forwarded = request.headers.get("x-forwarded-for", "")
    address = forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")
    digest = hashlib.sha256(email.lower().encode()).hexdigest()[:32]
    address_digest = hashlib.sha256(address.encode()).hexdigest()[:32]
    return [
        (f"e:{digest}", settings.max_failed_logins),
        (f"ip:{address_digest}", settings.ip_max_failed_logins),
    ]


def _aware(value):
    from datetime import UTC

    return value if value.tzinfo else value.replace(tzinfo=UTC)


def is_locked(db: Session, keys: list[tuple[str, int]]) -> bool:
    now = utcnow()
    for key, _ in keys:
        row = db.get(LoginThrottle, key)
        if row and row.locked_until and _aware(row.locked_until) > now:
            return True
    return False


def record_failure(db: Session, keys: list[tuple[str, int]]) -> None:
    settings = get_settings()
    now = utcnow()
    for key, limit in keys:
        row = db.get(LoginThrottle, key)
        if row is None:
            row = LoginThrottle(key=key, failures=0)
            db.add(row)
        if row.locked_until and _aware(row.locked_until) <= now:
            row.locked_until, row.failures = None, 0  # the lock expired: start counting again
        row.failures += 1
        if row.failures >= limit:
            row.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            row.failures = 0
    try:
        db.commit()
    except IntegrityError:  # two first failures at once: the other request counted it
        db.rollback()


def clear_email(db: Session, email: str) -> None:
    """Ends every lock on that address (the caller commits)."""
    digest = hashlib.sha256(email.lower().encode()).hexdigest()[:32]
    db.execute(delete(LoginThrottle).where(LoginThrottle.key.in_([f"e:{digest}", f"fe:{digest}"])))
