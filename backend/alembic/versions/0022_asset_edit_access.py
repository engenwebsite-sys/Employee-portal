"""Allow Super Admins to grant employees Assets edit access."""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("asset_edit_access", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_check_constraint(
        "asset_edit_requires_view", "users", "NOT asset_edit_access OR asset_view_access"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_users_asset_edit_requires_view"), "users", type_="check")
    op.drop_column("users", "asset_edit_access")
