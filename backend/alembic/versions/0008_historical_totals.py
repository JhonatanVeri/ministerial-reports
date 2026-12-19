"""historical totals

Revision ID: 0008
Revises: 0007
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "historical_totals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("church_id", sa.Uuid(), sa.ForeignKey("churches.id"), nullable=False, index=True),
        sa.Column("period", sa.Date(), nullable=False),
        sa.Column("tithes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("offerings", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_expenses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("church_id", "period", name="uq_historical_church_period"),
    )


def downgrade() -> None:
    op.drop_table("historical_totals")
