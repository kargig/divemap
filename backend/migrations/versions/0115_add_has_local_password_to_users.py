"""add has_local_password to users

Revision ID: 0115
Revises: 0114
Create Date: 2026-11-08 18:40:00.000000

"""

import sqlalchemy as sa
from alembic import op

revision = "0115"
down_revision = "0114"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "has_local_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    # Pure email/password accounts (no OAuth providers) already know a local password.
    op.execute(
        """
        UPDATE users
        SET has_local_password = 1
        WHERE google_id IS NULL
          AND facebook_id IS NULL
          AND apple_id IS NULL
        """
    )


def downgrade():
    op.drop_column("users", "has_local_password")
