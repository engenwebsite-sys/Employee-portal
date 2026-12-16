"""Store the current assignee name for a hardware asset."""

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hardware_assets", sa.Column("assigned_to", sa.String(150), nullable=True))


def downgrade() -> None:
    op.drop_column("hardware_assets", "assigned_to")
