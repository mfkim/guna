"""Add predictions ledger and analysis_snapshots cache tables.

Revision ID: 0003_predictions_and_snapshots
Revises: 0002_prizes_and_retailers
Create Date: 2026-12-13 01:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_predictions_and_snapshots"
down_revision: str | None = "0002_prizes_and_retailers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create predictions and analysis_snapshots tables."""
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("strategy", sa.String(length=64), nullable=False),
        sa.Column("games", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_predictions"),
        sa.UniqueConstraint("round", "label", name="uq_predictions_round_label"),
        sa.CheckConstraint("round >= 1", name="ck_predictions_round_positive"),
    )
    op.create_index("ix_predictions_round", "predictions", ["round"], unique=False)

    op.create_table(
        "analysis_snapshots",
        sa.Column("snapshot_key", sa.String(length=64), nullable=False),
        sa.Column("as_of_round", sa.Integer(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("snapshot_key", name="pk_analysis_snapshots"),
        sa.CheckConstraint("as_of_round >= 1", name="ck_analysis_snapshots_as_of_round_positive"),
    )


def downgrade() -> None:
    """Drop predictions and analysis_snapshots tables."""
    op.drop_table("analysis_snapshots")
    op.drop_index("ix_predictions_round", table_name="predictions")
    op.drop_table("predictions")
