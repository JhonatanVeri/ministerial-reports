import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.common import Timestamped, uuid_pk

BACKGROUND = "background"
GALLERY = "gallery"


class LoginImage(Base, Timestamped):
    """Pictures shown on the sign-in page: one background and a small gallery (system-wide)."""

    __tablename__ = "login_images"

    id: Mapped[uuid.UUID] = uuid_pk()
    slot: Mapped[str] = mapped_column(sa.String(16), index=True)
    position: Mapped[int] = mapped_column(default=0)
    storage_key: Mapped[str] = mapped_column(sa.String(255))
    resource_type: Mapped[str] = mapped_column(sa.String(16), default="image")
    file_format: Mapped[str] = mapped_column(sa.String(8))
    size_bytes: Mapped[int] = mapped_column(default=0)
    created_by: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, nullable=True)


class LoginThrottle(Base, Timestamped):
    """Failed sign-in counters by e-mail or address, so unknown e-mails are limited too."""

    __tablename__ = "login_throttles"

    key: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    failures: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
