"""add apple_id to users

Revision ID: 0114
Revises: 0113
Create Date: 2026-11-08 12:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

revision = "0114"
down_revision = "0113"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("apple_id", sa.String(length=255), nullable=True),
    )
    op.create_index(
        "ix_users_apple_id",
        "users",
        ["apple_id"],
        unique=True,
    )


def downgrade():
    op.drop_index("ix_users_apple_id", table_name="users")
    op.drop_column("users", "apple_id")
