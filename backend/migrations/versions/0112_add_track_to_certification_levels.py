"""add track column to certification_levels

Revision ID: 0112
Revises: 0111
Create Date: 2026-11-07 18:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

revision = "0112"
down_revision = "0111"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "certification_levels",
        sa.Column("track", sa.String(length=50), nullable=True),
    )
    op.create_index(
        "ix_certification_levels_track",
        "certification_levels",
        ["track"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_certification_levels_track", table_name="certification_levels"
    )
    op.drop_column("certification_levels", "track")
