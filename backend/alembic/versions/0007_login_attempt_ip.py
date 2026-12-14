"""login attempts keep the visitor IP

Revision ID: 0007
Revises: 0006

A nullable column added inline: no table rebuild on SQLite. Rows from before have no IP.
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("login_attempts", sa.Column("ip", sa.String(45), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("login_attempts") as batch:
        batch.drop_column("ip")
