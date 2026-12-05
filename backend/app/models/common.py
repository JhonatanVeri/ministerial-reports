import enum
import uuid
from datetime import UTC, date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)


def str_enum(enum_cls: type[enum.Enum]) -> sa.Enum:
    """Store enums as plain VARCHAR so migrations stay portable across databases."""
    return sa.Enum(
        enum_cls, native_enum=False, length=32, values_callable=lambda e: [m.value for m in e]
    )


def is_active_on(start: date, end: date | None, on: date) -> bool:
    return start <= on and (end is None or end >= on)


def today_local() -> date:
    """Today's date in Colombia (the server runs in UTC)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("America/Bogota")).date()
