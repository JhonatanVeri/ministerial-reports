import enum
import uuid
from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.common import str_enum, utcnow, uuid_pk


class ReportStatus(enum.StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    RECEIVED = "received"
    RETURNED = "returned"


class ServiceKind(enum.StrEnum):
    SUNDAY = "sunday"
    WEEKDAY = "weekday"


class Report(Base):
    """One report = one church + one month (period is the first day of that month)."""

    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = uuid_pk()
    church_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("churches.id"), index=True)
    period: Mapped[date]
    status: Mapped[ReportStatus] = mapped_column(str_enum(ReportStatus), default=ReportStatus.DRAFT)
    place: Mapped[str] = mapped_column(sa.String(160), default="")
    pastor_name: Mapped[str] = mapped_column(sa.String(160), default="")

    # Spiritual area
    converts: Mapped[int] = mapped_column(default=0)
    reinstated: Mapped[int] = mapped_column(default=0)
    integrated: Mapped[int] = mapped_column(default=0)
    transferred: Mapped[int] = mapped_column(default=0)
    retired: Mapped[int] = mapped_column(default=0)
    baptized_water: Mapped[int] = mapped_column(default=0)
    baptized_spirit: Mapped[int] = mapped_column(default=0)
    divine_healing: Mapped[int] = mapped_column(default=0)
    lay_members: Mapped[int] = mapped_column(default=0)
    deaths: Mapped[int] = mapped_column(default=0)
    active_members: Mapped[int] = mapped_column(default=0)
    inactive_members: Mapped[int] = mapped_column(default=0)
    adherents: Mapped[int] = mapped_column(default=0)
    averages: Mapped[dict] = mapped_column(sa.JSON, default=dict)

    # Money (Colombian pesos, whole numbers)
    previous_balance: Mapped[int] = mapped_column(sa.BigInteger, default=0)
    special_sunday_offering: Mapped[int] = mapped_column(sa.BigInteger, default=0)
    various_offerings: Mapped[int] = mapped_column(sa.BigInteger, default=0)  # "Varios"

    version: Mapped[int] = mapped_column(default=1)  # optimistic lock used by offline sync
    due_date: Mapped[date | None]
    snapshot: Mapped[dict | None] = mapped_column(sa.JSON)  # computed summary frozen on submit
    self_reviewed: Mapped[bool] = mapped_column(default=False)

    created_by: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"))
    submitted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    received_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    received_by: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    services: Mapped[list["ServiceRow"]] = relationship(
        cascade="all, delete-orphan", order_by="ServiceRow.date"
    )
    donors: Mapped[list["ReportDonor"]] = relationship(cascade="all, delete-orphan")
    expenses: Mapped[list["ExpenseLine"]] = relationship(
        cascade="all, delete-orphan", order_by="ExpenseLine.position"
    )

    __table_args__ = (sa.UniqueConstraint("church_id", "period", name="uq_report_church_period"),)


class ServiceRow(Base):
    """Attendance and collections for one date (Sunday or weekday meeting)."""

    __tablename__ = "report_services"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("reports.id"), index=True)
    date: Mapped[date]
    kind: Mapped[ServiceKind] = mapped_column(str_enum(ServiceKind), default=ServiceKind.SUNDAY)
    adults: Mapped[int] = mapped_column(default=0)
    children: Mapped[int] = mapped_column(default=0)
    tithes: Mapped[int] = mapped_column(sa.BigInteger, default=0)
    offerings: Mapped[int] = mapped_column(sa.BigInteger, default=0)


class ReportDonor(Base):
    """A named tither of the month (name and document copied, so the report is self-contained)."""

    __tablename__ = "report_donors"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("reports.id"), index=True)
    directory_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("directory_entries.id"))
    full_name: Mapped[str] = mapped_column(sa.String(160))
    document_id: Mapped[str] = mapped_column(sa.String(32))
    amount: Mapped[int] = mapped_column(sa.BigInteger, default=0)


class ExpenseLine(Base):
    __tablename__ = "report_expenses"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("reports.id"), index=True)
    rubro_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("rubros.id"))
    name: Mapped[str] = mapped_column(sa.String(200))
    amount: Mapped[int] = mapped_column(sa.BigInteger, default=0)
    is_sent: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)


class Attachment(Base):
    """Receipt (photo or PDF) tied to one income or expense line of a report."""

    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("reports.id"), index=True)
    line_type: Mapped[str] = mapped_column(sa.String(16))  # "service" | "expense"
    line_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid)
    storage_key: Mapped[str] = mapped_column(sa.String(255))
    resource_type: Mapped[str] = mapped_column(sa.String(16), default="image")
    file_format: Mapped[str] = mapped_column(sa.String(16), default="")
    original_name: Mapped[str] = mapped_column(sa.String(255))
    content_type: Mapped[str] = mapped_column(sa.String(100))
    size_bytes: Mapped[int]
    uploaded_by: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)
    archived_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    retain: Mapped[bool] = mapped_column(default=False)  # zonal can pin it against clean-up
    drive_file_id: Mapped[str | None] = mapped_column(sa.String(128))
    drive_url: Mapped[str | None] = mapped_column(sa.String(500))


class ReportEvent(Base):
    """Append-only history: who changed what and when."""

    __tablename__ = "report_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("reports.id"), index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"))
    event_type: Mapped[str] = mapped_column(sa.String(40))
    payload: Mapped[dict] = mapped_column(sa.JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("reports.id"), index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"))
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("attachments.id"))
    text: Mapped[str] = mapped_column(sa.Text)
    resolved: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)


class AccessRequestStatus(enum.StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"


class AccessRequest(Base):
    """A new pastor asks the zonal to open one previous report of the church."""

    __tablename__ = "access_requests"

    id: Mapped[uuid.UUID] = uuid_pk()
    requester_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"), index=True)
    church_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("churches.id"), index=True)
    period: Mapped[date]
    status: Mapped[AccessRequestStatus] = mapped_column(
        str_enum(AccessRequestStatus), default=AccessRequestStatus.PENDING
    )
    decided_by: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))


class HistoricalTotal(Base):
    """Money totals of a past month with no detailed report (first load of the system)."""

    __tablename__ = "historical_totals"
    __table_args__ = (
        sa.UniqueConstraint("church_id", "period", name="uq_historical_church_period"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    church_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("churches.id"), index=True)
    period: Mapped[date] = mapped_column(sa.Date)
    tithes: Mapped[int] = mapped_column(default=0)
    offerings: Mapped[int] = mapped_column(default=0)
    total_expenses: Mapped[int] = mapped_column(default=0)
    created_by: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)

    @property
    def total_entries(self) -> int:
        return self.tithes + self.offerings
