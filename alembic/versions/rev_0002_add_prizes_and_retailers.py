"""Add prize columns to draws and create retailers/winning_retailers tables.

Revision ID: 0002_prizes_and_retailers
Revises: 0001_create_draws
Create Date: 2026-12-13 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_prizes_and_retailers"
down_revision: str | None = "0001_create_draws"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Expand draws with prize columns and create retailer tables."""
    op.add_column("draws", sa.Column("total_sales_amount", sa.BigInteger(), nullable=True))
    op.add_column("draws", sa.Column("first_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("first_prize_amount", sa.BigInteger(), nullable=True))
    op.add_column("draws", sa.Column("first_auto_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("first_manual_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("first_semi_auto_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("second_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("second_prize_amount", sa.BigInteger(), nullable=True))
    op.add_column("draws", sa.Column("third_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("third_prize_amount", sa.BigInteger(), nullable=True))
    op.add_column("draws", sa.Column("fourth_winners", sa.Integer(), nullable=True))
    op.add_column("draws", sa.Column("fifth_winners", sa.Integer(), nullable=True))

    op.create_check_constraint(
        "ck_draws_total_sales_non_negative",
        "draws",
        "total_sales_amount IS NULL OR total_sales_amount >= 0",
    )
    op.create_check_constraint(
        "ck_draws_first_winners_non_negative",
        "draws",
        "first_winners IS NULL OR first_winners >= 0",
    )
    op.create_check_constraint(
        "ck_draws_first_prize_non_negative",
        "draws",
        "first_prize_amount IS NULL OR first_prize_amount >= 0",
    )

    op.create_table(
        "retailers",
        sa.Column("retailer_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.String(length=400), nullable=False),
        sa.Column("road_address", sa.String(length=300), nullable=True),
        sa.Column("region", sa.String(length=32), nullable=False),
        sa.Column("district", sa.String(length=64), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_online", sa.Boolean(), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=True),
        sa.Column("longitude", sa.Double(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("retailer_id", name="pk_retailers"),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="ck_retailers_latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="ck_retailers_longitude_range",
        ),
    )
    op.create_index("ix_retailers_region", "retailers", ["region"], unique=False)

    op.create_table(
        "winning_retailers",
        sa.Column("round", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("rank", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("retailer_id", sa.String(length=32), nullable=False),
        sa.Column("purchase_type", sa.String(length=16), nullable=False),
        sa.Column("win_count", sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint(
            "round",
            "rank",
            "retailer_id",
            "purchase_type",
            name="pk_winning_retailers",
        ),
        sa.ForeignKeyConstraint(
            ["round"],
            ["draws.round"],
            name="fk_winning_retailers_round_draws",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["retailer_id"],
            ["retailers.retailer_id"],
            name="fk_winning_retailers_retailer_id_retailers",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("rank IN (1, 2)", name="ck_winning_retailers_rank_1_or_2"),
        sa.CheckConstraint(
            "purchase_type IN ('auto', 'manual', 'semi_auto', 'unknown')",
            name="ck_winning_retailers_purchase_type_valid",
        ),
        sa.CheckConstraint("win_count >= 1", name="ck_winning_retailers_win_count_positive"),
    )
    op.create_index(
        "ix_winning_retailers_retailer_id",
        "winning_retailers",
        ["retailer_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop retailer tables and remove prize columns from draws."""
    op.drop_index("ix_winning_retailers_retailer_id", table_name="winning_retailers")
    op.drop_table("winning_retailers")
    op.drop_index("ix_retailers_region", table_name="retailers")
    op.drop_table("retailers")

    op.drop_constraint("ck_draws_first_prize_non_negative", "draws", type_="check")
    op.drop_constraint("ck_draws_first_winners_non_negative", "draws", type_="check")
    op.drop_constraint("ck_draws_total_sales_non_negative", "draws", type_="check")

    for col in (
        "fifth_winners",
        "fourth_winners",
        "third_prize_amount",
        "third_winners",
        "second_prize_amount",
        "second_winners",
        "first_semi_auto_winners",
        "first_manual_winners",
        "first_auto_winners",
        "first_prize_amount",
        "first_winners",
        "total_sales_amount",
    ):
        op.drop_column("draws", col)
