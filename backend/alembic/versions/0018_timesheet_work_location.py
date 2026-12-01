"""Record the optional work location for each daily timesheet."""

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("timesheet_entries", sa.Column("work_location", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("timesheet_entries", "work_location")
