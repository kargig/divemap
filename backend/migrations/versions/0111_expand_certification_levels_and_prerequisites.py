"""expand certification levels and prerequisites

Revision ID: 0111
Revises: 0110
Create Date: 2026-11-01 12:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

revision = "0111"
down_revision = "0110"
branch_labels = None
depends_on = None


def upgrade():
    # 1. Expand certification_levels table
    op.add_column(
        "certification_levels",
        sa.Column("slug", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("status", sa.String(length=50), server_default="active", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("version_year", sa.Integer(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("progression_order", sa.Integer(), server_default="1", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column(
            "superseded_by_id",
            sa.Integer(),
            sa.ForeignKey("certification_levels.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "certification_levels",
        sa.Column("apparatus_type", sa.String(length=50), server_default="open_circuit", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("is_unit_specific", sa.Boolean(), server_default=sa.text("0"), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("overhead_environment", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("max_depth_meters", sa.Integer(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("depth_conditions", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("deco_regime", sa.String(length=50), server_default="no_decompression", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("max_deco_time_minutes", sa.Integer(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("bottom_gas_type", sa.String(length=50), server_default="air", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("diluent_type", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("max_oxygen_percent", sa.Integer(), server_default="21", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("min_oxygen_percent", sa.Integer(), server_default="21", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("max_deco_stages", sa.Integer(), server_default="0", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("bailout_cylinders", sa.Integer(), server_default="0", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("allowed_configurations", sa.JSON(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("mandatory_rig", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("min_age", sa.Integer(), server_default="15", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("min_logged_dives", sa.Integer(), server_default="0", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("min_ccr_hours", sa.Integer(), server_default="0", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("dive_experience_conditions", sa.Text(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("special_entry_requirements", sa.Text(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("unsupervised_buddy_diving", sa.Boolean(), server_default=sa.text("1"), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("qualifications_summary", sa.JSON(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("dive_center_notes", sa.Text(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("course_duration", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("min_training_dives", sa.Integer(), server_default="0", nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("classroom_hours", sa.Integer(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("course_summary", sa.Text(), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("iso_standard", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("equivalency_tier", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "certification_levels",
        sa.Column("equivalency_summary", sa.Text(), nullable=True),
    )

    op.create_index(
        "ix_certification_levels_slug",
        "certification_levels",
        ["slug"],
    )
    op.create_index(
        "ix_certification_levels_status",
        "certification_levels",
        ["status"],
    )
    op.create_index(
        "ix_certification_levels_progression_order",
        "certification_levels",
        ["progression_order"],
    )
    op.create_index(
        "ix_certification_levels_equivalency_tier",
        "certification_levels",
        ["equivalency_tier"],
    )

    # 2. Create certification_prerequisites join table
    op.create_table(
        "certification_prerequisites",
        sa.Column(
            "certification_id",
            sa.Integer(),
            sa.ForeignKey("certification_levels.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "prerequisite_id",
            sa.Integer(),
            sa.ForeignKey("certification_levels.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("is_mandatory", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("relationship_type", sa.String(length=50), server_default="direct_precursor", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
    )

    # 3. Create certification_comparison_cache table
    op.create_table(
        "certification_comparison_cache",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("cache_key", sa.String(length=255), unique=True, nullable=False),
        sa.Column("comparison_matrix", sa.JSON(), nullable=False),
        sa.Column("agent_analysis", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
    )
    op.create_index(
        "ix_certification_comparison_cache_cache_key",
        "certification_comparison_cache",
        ["cache_key"],
    )


def downgrade():
    op.drop_index("ix_certification_comparison_cache_cache_key", table_name="certification_comparison_cache")
    op.drop_table("certification_comparison_cache")

    op.drop_table("certification_prerequisites")

    op.drop_index("ix_certification_levels_equivalency_tier", table_name="certification_levels")
    op.drop_index("ix_certification_levels_progression_order", table_name="certification_levels")
    op.drop_index("ix_certification_levels_status", table_name="certification_levels")
    op.drop_index("ix_certification_levels_slug", table_name="certification_levels")

    op.drop_column("certification_levels", "equivalency_summary")
    op.drop_column("certification_levels", "equivalency_tier")
    op.drop_column("certification_levels", "iso_standard")
    op.drop_column("certification_levels", "course_summary")
    op.drop_column("certification_levels", "classroom_hours")
    op.drop_column("certification_levels", "min_training_dives")
    op.drop_column("certification_levels", "course_duration")
    op.drop_column("certification_levels", "dive_center_notes")
    op.drop_column("certification_levels", "qualifications_summary")
    op.drop_column("certification_levels", "unsupervised_buddy_diving")
    op.drop_column("certification_levels", "special_entry_requirements")
    op.drop_column("certification_levels", "dive_experience_conditions")
    op.drop_column("certification_levels", "min_ccr_hours")
    op.drop_column("certification_levels", "min_logged_dives")
    op.drop_column("certification_levels", "min_age")
    op.drop_column("certification_levels", "mandatory_rig")
    op.drop_column("certification_levels", "allowed_configurations")
    op.drop_column("certification_levels", "bailout_cylinders")
    op.drop_column("certification_levels", "max_deco_stages")
    op.drop_column("certification_levels", "min_oxygen_percent")
    op.drop_column("certification_levels", "max_oxygen_percent")
    op.drop_column("certification_levels", "diluent_type")
    op.drop_column("certification_levels", "bottom_gas_type")
    op.drop_column("certification_levels", "max_deco_time_minutes")
    op.drop_column("certification_levels", "deco_regime")
    op.drop_column("certification_levels", "depth_conditions")
    op.drop_column("certification_levels", "max_depth_meters")
    op.drop_column("certification_levels", "overhead_environment")
    op.drop_column("certification_levels", "is_unit_specific")
    op.drop_column("certification_levels", "apparatus_type")
    op.drop_column("certification_levels", "superseded_by_id")
    op.drop_column("certification_levels", "progression_order")
    op.drop_column("certification_levels", "version_year")
    op.drop_column("certification_levels", "status")
    op.drop_column("certification_levels", "slug")
