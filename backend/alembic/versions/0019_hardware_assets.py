"""Add the Super Admin hardware inventory."""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hardware_assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("brand_model", sa.String(150)),
        sa.Column("serial_or_tag", sa.String(100)),
        sa.Column("acquisition", sa.String(15), nullable=False),
        sa.Column("vendor", sa.String(150)),
        sa.Column("purchase_date", sa.Date()),
        sa.Column("rental_start_date", sa.Date()),
        sa.Column("rental_return_date", sa.Date()),
    )


def downgrade() -> None:
    op.drop_table("hardware_assets")
