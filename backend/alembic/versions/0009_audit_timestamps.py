"""audit columns (created_at / updated_at) on every table

Revision ID: 0009
Revises: 0008
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CREATED = ['directory_entries', 'historical_totals', 'parameters', 'pastor_assignments', 'report_donors', 'report_expenses', 'report_services', 'rubro_churches', 'rubros', 'zone_assignments']
UPDATED = ['access_requests', 'attachments', 'churches', 'directory_entries', 'login_images', 'observations', 'parameters', 'pastor_assignments', 'report_donors', 'report_events', 'report_expenses', 'report_services', 'rubro_churches', 'rubros', 'users', 'zone_assignments', 'zones']


def _column(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    for table in CREATED:
        with op.batch_alter_table(table) as batch:
            batch.add_column(_column("created_at"))
    for table in UPDATED:
        with op.batch_alter_table(table) as batch:
            batch.add_column(_column("updated_at"))


def downgrade() -> None:
    for table in UPDATED:
        with op.batch_alter_table(table) as batch:
            batch.drop_column("updated_at")
    for table in CREATED:
        with op.batch_alter_table(table) as batch:
            batch.drop_column("created_at")
