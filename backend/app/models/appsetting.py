import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.common import Timestamped


class AppSetting(Base, Timestamped):
    """Small system-wide settings the administrator changes from the app (key → JSON value)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(sa.JSON, default=dict)
