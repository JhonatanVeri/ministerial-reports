"""email login code

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("login_code_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("login_code_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("login_code_attempts", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("login_code_sent_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("login_code_sent_at")
        batch.drop_column("login_code_attempts")
        batch.drop_column("login_code_expires_at")
        batch.drop_column("login_code_hash")
