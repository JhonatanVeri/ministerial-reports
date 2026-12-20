import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.common import Timestamped, uuid_pk


class ActivityLog(Base, Timestamped):
    """Append-only record of account and organisation actions.

    Report actions are not copied here: they already live in `report_events`.
    """

    __tablename__ = "activity_logs"

    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(sa.String(40))
    target: Mapped[str] = mapped_column(sa.String(255))
    # Lets a zonal pastor see what happened in their own zone (empty: administrator only)
    zone_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("zones.id"), index=True)
