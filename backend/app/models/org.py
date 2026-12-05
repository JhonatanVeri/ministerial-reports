import enum
import uuid
from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.common import str_enum, utcnow, uuid_pk


class Role(enum.StrEnum):
    ADMIN = "admin"
    ZONAL = "zonal"
    PASTOR = "pastor"


class AssignmentKind(enum.StrEnum):
    TITULAR = "titular"
    CARETAKER = "caretaker"


class Zone(Base):
    __tablename__ = "zones"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(sa.String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)
    # Google Drive account of the zone for the receipt archive (token stored encrypted)
    drive_refresh_token: Mapped[str | None] = mapped_column(sa.String(1000))
    drive_folder_id: Mapped[str | None] = mapped_column(sa.String(128))

    churches: Mapped[list["Church"]] = relationship(back_populates="zone")


class Church(Base):
    __tablename__ = "churches"

    id: Mapped[uuid.UUID] = uuid_pk()
    zone_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("zones.id"), index=True)
    name: Mapped[str] = mapped_column(sa.String(160))
    place: Mapped[str] = mapped_column(sa.String(160), default="")
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)

    zone: Mapped[Zone] = relationship(back_populates="churches")

    __table_args__ = (sa.UniqueConstraint("zone_id", "name", name="uq_church_zone_name"),)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(sa.String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(sa.String(160))
    phone: Mapped[str] = mapped_column(sa.String(40), default="")
    role: Mapped[Role] = mapped_column(str_enum(Role))
    password_hash: Mapped[str | None] = mapped_column(sa.String(255))
    is_active: Mapped[bool] = mapped_column(default=True)
    # Rotated on every login: only the latest session stays valid (one session per user).
    session_id: Mapped[str | None] = mapped_column(sa.String(64))
    # Brute-force protection: consecutive failures lock the account for a while.
    failed_logins: Mapped[int] = mapped_column(default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    # Optional TOTP two-factor authentication (zonal and admin).
    totp_secret: Mapped[str | None] = mapped_column(sa.String(255))  # encrypted
    data_notice_accepted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    totp_enabled: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    # SHA-256 hashes of the unused one-time recovery codes for two-factor
    recovery_code_hashes: Mapped[list[str] | None] = mapped_column(sa.JSON)
    # E-mailed one-time login code (HMAC hash, expiry, wrong attempts so far)
    login_code_hash: Mapped[str | None] = mapped_column(sa.String(64))
    login_code_expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    login_code_attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    login_code_sent_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=utcnow)


class ZoneAssignment(Base):
    """Period during which a zonal pastor is responsible for a zone."""

    __tablename__ = "zone_assignments"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"), index=True)
    zone_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("zones.id"), index=True)
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    expected_end_date: Mapped[date | None]  # informational, from the statutes (3 + 3 years)


class PastorAssignment(Base):
    """Links a pastor to a church. History is kept; reports belong to the church."""

    __tablename__ = "pastor_assignments"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"), index=True)
    church_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("churches.id"), index=True)
    kind: Mapped[AssignmentKind] = mapped_column(str_enum(AssignmentKind))
    start_date: Mapped[date]
    end_date: Mapped[date | None]


class DirectoryEntry(Base):
    """A person known to one church. Deliberately NOT shared between churches."""

    __tablename__ = "directory_entries"

    id: Mapped[uuid.UUID] = uuid_pk()
    church_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("churches.id"), index=True)
    full_name: Mapped[str] = mapped_column(sa.String(160))
    document_id: Mapped[str] = mapped_column(sa.String(32))
    address: Mapped[str | None] = mapped_column(sa.String(255))
    is_active: Mapped[bool] = mapped_column(default=True)

    __table_args__ = (
        sa.UniqueConstraint("church_id", "document_id", name="uq_directory_church_document"),
    )
