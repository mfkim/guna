"""Create draws table with integrity constraints.

Revision ID: 0001_create_draws
Revises:
Create Date: 2026-12-12 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_create_draws"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the immutable draws table."""
    op.create_table(
        "draws",
        sa.Column("round", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("drawn_on", sa.Date(), nullable=False),
        sa.Column("n1", sa.SmallInteger(), nullable=False),
        sa.Column("n2", sa.SmallInteger(), nullable=False),
        sa.Column("n3", sa.SmallInteger(), nullable=False),
        sa.Column("n4", sa.SmallInteger(), nullable=False),
        sa.Column("n5", sa.SmallInteger(), nullable=False),
        sa.Column("n6", sa.SmallInteger(), nullable=False),
        sa.Column("bonus", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("round", name="pk_draws"),
        sa.UniqueConstraint("drawn_on", name="uq_draws_drawn_on"),
        sa.CheckConstraint("round >= 1", name="ck_draws_round_positive"),
        sa.CheckConstraint("n1 >= 1", name="ck_draws_n1_min"),
        sa.CheckConstraint("n6 <= 45", name="ck_draws_n6_max"),
        sa.CheckConstraint(
            "n1 < n2 AND n2 < n3 AND n3 < n4 AND n4 < n5 AND n5 < n6",
            name="ck_draws_strict_ascending",
        ),
        sa.CheckConstraint("bonus >= 1 AND bonus <= 45", name="ck_draws_bonus_range"),
        sa.CheckConstraint("bonus NOT IN (n1, n2, n3, n4, n5, n6)", name="ck_draws_bonus_distinct"),
        sa.CheckConstraint("EXTRACT(ISODOW FROM drawn_on) = 6", name="ck_draws_drawn_on_saturday"),
    )


def downgrade() -> None:
    """Drop the draws table."""
    op.drop_table("draws")
