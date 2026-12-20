import enum
import uuid
from datetime import UTC, date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class Timestamped:
    """Audit columns every table carries: when the row was created and last changed (UTC)."""

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), default=utcnow, server_default=sa.func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=sa.func.now()
    )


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


def local_date(moment: datetime) -> date:
    """The Colombian calendar day of a stored (UTC) moment."""
    from zoneinfo import ZoneInfo

    aware = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
    return aware.astimezone(ZoneInfo("America/Bogota")).date()
