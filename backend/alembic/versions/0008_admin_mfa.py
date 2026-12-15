"""two-step login for the admin panel

Revision ID: 0008
Revises: 0007

Columns added inline, all nullable or with a server default: no table rebuild on SQLite.
Existing users start without a second step and are asked to set one up at their next login.
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admin_users", sa.Column("totp_secret", sa.String(64), nullable=True))
    op.add_column("admin_users", sa.Column("totp_enabled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("admin_users", sa.Column("totp_last_step", sa.Integer(), nullable=True))
    op.add_column("admin_users", sa.Column("recovery_code_hashes", sa.JSON(), nullable=True))
    op.add_column(
        "admin_sessions",
        sa.Column("mfa_pending", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "admin_sessions",
        sa.Column("failed_codes", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    with op.batch_alter_table("admin_sessions") as batch:
        batch.drop_column("failed_codes")
        batch.drop_column("mfa_pending")
    with op.batch_alter_table("admin_users") as batch:
        batch.drop_column("recovery_code_hashes")
        batch.drop_column("totp_last_step")
        batch.drop_column("totp_enabled_at")
        batch.drop_column("totp_secret")
