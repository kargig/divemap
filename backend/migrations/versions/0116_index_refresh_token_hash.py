"""add unique index on refresh_tokens.token_hash

Revision ID: 0116
Revises: 0115
Create Date: 2026-12-29 16:00:00.000000

"""

from alembic import op

revision = "0116"
down_revision = "0115"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        op.f("ix_refresh_tokens_token_hash"),
        "refresh_tokens",
        ["token_hash"],
        unique=True,
    )


def downgrade():
    op.drop_index(op.f("ix_refresh_tokens_token_hash"), table_name="refresh_tokens")
