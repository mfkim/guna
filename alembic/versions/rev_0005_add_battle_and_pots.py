"""Add weekly prediction battle and group lotto pot tables.

Revision ID: 0005_battle_and_pots
Revises: 0004_users_ledger_community
Create Date: 2026-12-27 12:55:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_battle_and_pots"
down_revision: str | None = "0004_users_ledger_community"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create weekly_battle_entries, lotto_pots, and lotto_pot_entries tables."""
    op.create_table(
        "weekly_battle_entries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("numbers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("motto", sa.String(length=60), nullable=True),
        sa.Column("matches", sa.SmallInteger(), nullable=True),
        sa.Column(
            "bonus_matched",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("rank", sa.SmallInteger(), nullable=True),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "round >= 1",
            name=op.f("ck_weekly_battle_entries_round_positive"),
        ),
        sa.CheckConstraint(
            "matches IS NULL OR (matches >= 0 AND matches <= 6)",
            name=op.f("ck_weekly_battle_entries_matches_range"),
        ),
        sa.CheckConstraint(
            "rank IS NULL OR (rank >= 1 AND rank <= 5)",
            name=op.f("ck_weekly_battle_entries_rank_range"),
        ),
        sa.CheckConstraint(
            "points IS NULL OR points >= 0",
            name=op.f("ck_weekly_battle_entries_points_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_weekly_battle_entries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_weekly_battle_entries")),
        sa.UniqueConstraint("round", "user_id", name="uq_weekly_battle_round_user"),
    )
    op.create_index(
        op.f("ix_weekly_battle_entries_round"),
        "weekly_battle_entries",
        ["round"],
        unique=False,
    )
    op.create_index(
        op.f("ix_weekly_battle_entries_user_id"),
        "weekly_battle_entries",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "lotto_pots",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("invite_code", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("host_nickname", sa.String(length=40), nullable=False),
        sa.Column("host_user_id", sa.BigInteger(), nullable=True),
        sa.Column("note", sa.String(length=200), nullable=True),
        sa.Column(
            "entry_cost_krw",
            sa.Integer(),
            server_default=sa.text("1000"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("round >= 1", name=op.f("ck_lotto_pots_round_positive")),
        sa.CheckConstraint(
            "entry_cost_krw >= 0",
            name=op.f("ck_lotto_pots_entry_cost_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["host_user_id"],
            ["users.id"],
            name=op.f("fk_lotto_pots_host_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lotto_pots")),
    )
    op.create_index(
        op.f("ix_lotto_pots_invite_code"),
        "lotto_pots",
        ["invite_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_lotto_pots_round"),
        "lotto_pots",
        ["round"],
        unique=False,
    )
    op.create_index(
        op.f("ix_lotto_pots_host_user_id"),
        "lotto_pots",
        ["host_user_id"],
        unique=False,
    )

    op.create_table(
        "lotto_pot_entries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("pot_id", sa.BigInteger(), nullable=False),
        sa.Column("participant_name", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("numbers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["pot_id"],
            ["lotto_pots.id"],
            name=op.f("fk_lotto_pot_entries_pot_id_lotto_pots"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_lotto_pot_entries_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lotto_pot_entries")),
    )
    op.create_index(
        op.f("ix_lotto_pot_entries_pot_id"),
        "lotto_pot_entries",
        ["pot_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_lotto_pot_entries_user_id"),
        "lotto_pot_entries",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop Phase 6 tables in reverse dependency order."""
    op.drop_index(op.f("ix_lotto_pot_entries_user_id"), table_name="lotto_pot_entries")
    op.drop_index(op.f("ix_lotto_pot_entries_pot_id"), table_name="lotto_pot_entries")
    op.drop_table("lotto_pot_entries")

    op.drop_index(op.f("ix_lotto_pots_host_user_id"), table_name="lotto_pots")
    op.drop_index(op.f("ix_lotto_pots_round"), table_name="lotto_pots")
    op.drop_index(op.f("ix_lotto_pots_invite_code"), table_name="lotto_pots")
    op.drop_table("lotto_pots")

    op.drop_index(op.f("ix_weekly_battle_entries_user_id"), table_name="weekly_battle_entries")
    op.drop_index(op.f("ix_weekly_battle_entries_round"), table_name="weekly_battle_entries")
    op.drop_table("weekly_battle_entries")
