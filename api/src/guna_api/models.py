"""SQLAlchemy 2 ORM models for users, sessions, official draws, and ledger entries."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from guna_api.db import Base


class UserRow(Base):
    """Registered user account."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("char_length(nickname) >= 2", name="nickname_min_len"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    nickname: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RefreshTokenRow(Base):
    """Rotating refresh token session record with replay-detection family ID."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    family_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("refresh_tokens.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class DrawRow(Base):
    """Official Donghaeng Lottery 6/45 draw result and prize breakdown."""

    __tablename__ = "draws"

    round: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    drawn_on: Mapped[date] = mapped_column(Date, nullable=False)
    n1: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n2: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n3: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n4: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n5: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n6: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    bonus: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    first_prize_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    first_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    second_prize_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    third_prize_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    total_sales: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LedgerEntryRow(Base):
    """User ledger record saved from QR scan, recommended picks, or manual input."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "client_entry_id", name="uq_ledger_user_client_entry"),
        UniqueConstraint("user_id", "ticket_fingerprint", name="uq_ledger_user_fingerprint"),
        CheckConstraint("game_count >= 1 AND game_count <= 5", name="ledger_game_count_range"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    round: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    ticket_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    client_entry_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_qr_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    is_purchased: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    games: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    game_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    total_cost_krw: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    best_rank: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    win_count: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    total_gross_prize_krw: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    total_tax_krw: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    total_net_prize_krw: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    claim_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_claimed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    memo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
