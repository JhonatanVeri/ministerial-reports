"""Remember that something already happened, until a moment in time.

Used for one-time codes and reminder e-mails. The entries live in the rate-limit table, which is
already a "key with an expiry" shared by every serverless instance.
"""

import hashlib
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models import LoginThrottle
from app.models.common import as_utc, utcnow


def _key(value: str) -> str:
    return "o:" + hashlib.sha256(value.encode()).hexdigest()[:40]


def seen(db: Session, value: str) -> bool:
    row = db.get(LoginThrottle, _key(value))
    return bool(row and row.locked_until and as_utc(row.locked_until) > utcnow())


def mark(db: Session, value: str, lasts: timedelta) -> None:
    """The caller commits."""
    key = _key(value)
    row = db.get(LoginThrottle, key) or LoginThrottle(key=key, failures=0)
    row.locked_until = utcnow() + lasts
    db.add(row)
    db.flush()
