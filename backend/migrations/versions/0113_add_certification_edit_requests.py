"""add has_custom_edits, seed_slug and certification_edit_requests

Revision ID: 0113
Revises: 0112
Create Date: 2026-11-07 19:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

revision = "0113"
down_revision = "0112"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "certification_levels",
        sa.Column(
            "has_custom_edits",
            sa.Boolean(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.add_column(
        "certification_levels",
        sa.Column(
            "official_reference_url",
            sa.String(length=500),
            nullable=True,
        ),
    )
    op.add_column(
        "certification_levels",
        sa.Column("seed_slug", sa.String(length=255), nullable=True),
    )
    op.create_index(
        "ix_certification_levels_has_custom_edits",
        "certification_levels",
        ["has_custom_edits"],
        unique=False,
    )
    op.create_index(
        "ix_certification_levels_seed_slug",
        "certification_levels",
        ["seed_slug"],
        unique=False,
    )

    op.create_table(
        "certification_edit_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("certification_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("proposed_changes", sa.JSON(), nullable=False),
        sa.Column("reference_url", sa.String(length=500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["certification_id"],
            ["certification_levels.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["reviewed_by_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_certification_edit_requests_id",
        "certification_edit_requests",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_certification_edit_requests_certification_id",
        "certification_edit_requests",
        ["certification_id"],
        unique=False,
    )
    op.create_index(
        "ix_certification_edit_requests_user_id",
        "certification_edit_requests",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_certification_edit_requests_status",
        "certification_edit_requests",
        ["status"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_certification_edit_requests_status",
        table_name="certification_edit_requests",
    )
    op.drop_index(
        "ix_certification_edit_requests_user_id",
        table_name="certification_edit_requests",
    )
    op.drop_index(
        "ix_certification_edit_requests_certification_id",
        table_name="certification_edit_requests",
    )
    op.drop_index(
        "ix_certification_edit_requests_id",
        table_name="certification_edit_requests",
    )
    op.drop_table("certification_edit_requests")

    op.drop_index(
        "ix_certification_levels_seed_slug",
        table_name="certification_levels",
    )
    op.drop_index(
        "ix_certification_levels_has_custom_edits",
        table_name="certification_levels",
    )
    op.drop_column("certification_levels", "seed_slug")
    op.drop_column("certification_levels", "official_reference_url")
    op.drop_column("certification_levels", "has_custom_edits")
