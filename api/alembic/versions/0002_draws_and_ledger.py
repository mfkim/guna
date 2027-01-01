"""Create draws and ledger_entries tables.

Revision ID: 0002_draws_and_ledger
Revises: 0001_users_sessions
Create Date: 2027-01-01 09:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_draws_and_ledger"
down_revision: str | None = "0001_users_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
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
        sa.Column("first_prize_amount", sa.BigInteger(), nullable=True),
        sa.Column("first_winners", sa.Integer(), nullable=True),
        sa.Column("second_prize_amount", sa.BigInteger(), nullable=True),
        sa.Column("third_prize_amount", sa.BigInteger(), nullable=True),
        sa.Column("total_sales", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("round", name=op.f("pk_draws")),
    )

    op.create_table(
        "ledger_entries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("ticket_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("client_entry_id", sa.String(length=64), nullable=True),
        sa.Column(
            "is_qr_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_purchased",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("games", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("game_count", sa.SmallInteger(), nullable=False),
        sa.Column("total_cost_krw", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("best_rank", sa.SmallInteger(), nullable=True),
        sa.Column(
            "win_count",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_gross_prize_krw",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_tax_krw",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_net_prize_krw",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("claim_deadline", sa.Date(), nullable=True),
        sa.Column(
            "is_claimed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("memo", sa.String(length=120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "game_count >= 1 AND game_count <= 5",
            name=op.f("ck_ledger_entries_ledger_game_count_range"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_ledger_entries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ledger_entries")),
        sa.UniqueConstraint("user_id", "client_entry_id", name="uq_ledger_user_client_entry"),
        sa.UniqueConstraint("user_id", "ticket_fingerprint", name="uq_ledger_user_fingerprint"),
    )
    op.create_index(op.f("ix_ledger_entries_round"), "ledger_entries", ["round"], unique=False)
    op.create_index(
        op.f("ix_ledger_entries_ticket_fingerprint"),
        "ledger_entries",
        ["ticket_fingerprint"],
        unique=False,
    )
    op.create_index(op.f("ix_ledger_entries_user_id"), "ledger_entries", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ledger_entries_user_id"), table_name="ledger_entries")
    op.drop_index(op.f("ix_ledger_entries_ticket_fingerprint"), table_name="ledger_entries")
    op.drop_index(op.f("ix_ledger_entries_round"), table_name="ledger_entries")
    op.drop_table("ledger_entries")
    op.drop_table("draws")
