import enum
import uuid
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.common import Timestamped, str_enum, uuid_pk


class ParamKey(enum.StrEnum):
    DISTRICT_PCT = "district_pct"  # basis points (1000 = 10.00 %)
    FINCA_PCT = "finca_pct"  # basis points
    DEADLINE_DAY = "deadline_day"  # day of the following month


class Parameter(Base, Timestamped):
    """A configurable value with validity dates and an optional per-church override.

    Rows are never edited in place: a change closes the previous row and opens a new one so
    past reports keep the values that were in force when they were written.
    """

    __tablename__ = "parameters"

    id: Mapped[uuid.UUID] = uuid_pk()
    zone_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("zones.id"), index=True)
    church_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("churches.id"), index=True)
    key: Mapped[ParamKey] = mapped_column(str_enum(ParamKey))
    value: Mapped[int]
    round_to: Mapped[int] = mapped_column(default=0)  # round DOWN to a multiple (0 = no rounding)
    valid_from: Mapped[date]
    valid_to: Mapped[date | None]


class RubroKind(enum.StrEnum):
    PERCENT = "percent"  # computed by the system as a percentage of the month entries
    FREE_AMOUNT = "free_amount"  # each pastor types the amount (e.g. special offering)


class Rubro(Base, Timestamped):
    """Expense item added by the zonal pastor (permanent, one month or n months)."""

    __tablename__ = "rubros"

    id: Mapped[uuid.UUID] = uuid_pk()
    zone_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("zones.id"), index=True)
    name: Mapped[str] = mapped_column(sa.String(160))
    kind: Mapped[RubroKind] = mapped_column(str_enum(RubroKind))
    value_bp: Mapped[int] = mapped_column(default=0)  # only for PERCENT
    round_to: Mapped[int] = mapped_column(default=0)
    is_sent: Mapped[bool] = mapped_column(default=True)  # counted in "dineros a enviar"
    applies_to_all: Mapped[bool] = mapped_column(default=True)
    first_period: Mapped[date]  # first day of the first month it applies to
    last_period: Mapped[date | None]  # NULL = permanent
    is_active: Mapped[bool] = mapped_column(default=True)


class RubroChurch(Base, Timestamped):
    __tablename__ = "rubro_churches"

    rubro_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("rubros.id"), primary_key=True)
    church_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("churches.id"), primary_key=True)
