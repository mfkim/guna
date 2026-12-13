"""SQLAlchemy ORM schema for Korean Lotto 6/45."""

from datetime import date, datetime
from typing import Self, cast

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    MetaData,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from lotto.models import Draw, DrawPrize, PurchaseType, Retailer, WinningRetailerEvent

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base with deterministic constraint naming for Alembic."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class DrawRow(Base):
    """Historical draw record and prize breakdown stored in PostgreSQL."""

    __tablename__ = "draws"
    __table_args__ = (
        CheckConstraint("round >= 1", name="round_positive"),
        CheckConstraint("n1 >= 1", name="n1_min"),
        CheckConstraint("n6 <= 45", name="n6_max"),
        CheckConstraint(
            "n1 < n2 AND n2 < n3 AND n3 < n4 AND n4 < n5 AND n5 < n6",
            name="strict_ascending",
        ),
        CheckConstraint("bonus >= 1 AND bonus <= 45", name="bonus_range"),
        CheckConstraint("bonus NOT IN (n1, n2, n3, n4, n5, n6)", name="bonus_distinct"),
        CheckConstraint("EXTRACT(ISODOW FROM drawn_on) = 6", name="drawn_on_saturday"),
        CheckConstraint(
            "total_sales_amount IS NULL OR total_sales_amount >= 0",
            name="total_sales_non_negative",
        ),
        CheckConstraint(
            "first_winners IS NULL OR first_winners >= 0",
            name="first_winners_non_negative",
        ),
        CheckConstraint(
            "first_prize_amount IS NULL OR first_prize_amount >= 0",
            name="first_prize_non_negative",
        ),
    )

    round: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    drawn_on: Mapped[date] = mapped_column(Date, nullable=False, unique=True)
    n1: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n2: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n3: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n4: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n5: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    n6: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    bonus: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    total_sales_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    first_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_prize_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    first_auto_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_manual_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_semi_auto_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    second_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    second_prize_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    third_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    third_prize_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    fourth_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fifth_winners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    @classmethod
    def from_domain(cls, draw: Draw) -> Self:
        """Build an ORM row from a validated domain ``Draw``."""
        n1, n2, n3, n4, n5, n6 = draw.numbers
        return cls(
            round=draw.round,
            drawn_on=draw.drawn_on,
            n1=n1,
            n2=n2,
            n3=n3,
            n4=n4,
            n5=n5,
            n6=n6,
            bonus=draw.bonus,
        )

    def to_domain(self) -> Draw:
        """Convert this ORM row back into a domain ``Draw``."""
        return Draw(
            round=self.round,
            drawn_on=self.drawn_on,
            numbers=(self.n1, self.n2, self.n3, self.n4, self.n5, self.n6),
            bonus=self.bonus,
        )

    def apply_prize(self, prize: DrawPrize) -> bool:
        """Apply prize metadata onto this row; return True if any column changed."""
        updates = {
            "total_sales_amount": prize.total_sales_amount,
            "first_winners": prize.first_winners,
            "first_prize_amount": prize.first_prize_amount,
            "first_auto_winners": prize.first_auto_winners,
            "first_manual_winners": prize.first_manual_winners,
            "first_semi_auto_winners": prize.first_semi_auto_winners,
            "second_winners": prize.second_winners,
            "second_prize_amount": prize.second_prize_amount,
            "third_winners": prize.third_winners,
            "third_prize_amount": prize.third_prize_amount,
            "fourth_winners": prize.fourth_winners,
            "fifth_winners": prize.fifth_winners,
        }
        changed = False
        for field, value in updates.items():
            if getattr(self, field) != value:
                setattr(self, field, value)
                changed = True
        return changed


class RetailerRow(Base):
    """Master table of official Lotto 6/45 retail stores."""

    __tablename__ = "retailers"
    __table_args__ = (
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="longitude_range",
        ),
    )

    retailer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(400), nullable=False)
    road_address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    region: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    district: Mapped[str | None] = mapped_column(String(64), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Double, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Double, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    @classmethod
    def from_domain(cls, retailer: Retailer) -> Self:
        return cls(
            retailer_id=retailer.retailer_id,
            name=retailer.name,
            address=retailer.address,
            road_address=retailer.road_address,
            region=retailer.region,
            district=retailer.district,
            phone=retailer.phone,
            status=retailer.status,
            is_online=retailer.is_online,
            latitude=retailer.latitude,
            longitude=retailer.longitude,
        )

    def to_domain(self) -> Retailer:
        return Retailer(
            retailer_id=self.retailer_id,
            name=self.name,
            address=self.address,
            road_address=self.road_address,
            region=self.region,
            district=self.district,
            phone=self.phone,
            status=self.status,
            is_online=self.is_online,
            latitude=self.latitude,
            longitude=self.longitude,
        )

    def apply_domain(self, retailer: Retailer) -> bool:
        """Update mutable store attributes; return True if any attribute changed."""
        updates = {
            "name": retailer.name,
            "address": retailer.address,
            "road_address": retailer.road_address,
            "region": retailer.region,
            "district": retailer.district,
            "phone": retailer.phone,
            "status": retailer.status,
            "is_online": retailer.is_online,
            "latitude": retailer.latitude,
            "longitude": retailer.longitude,
        }
        changed = False
        for field, value in updates.items():
            if getattr(self, field) != value:
                setattr(self, field, value)
                changed = True
        return changed


class WinningRetailerRow(Base):
    """Fact table of 1st and 2nd prize winning events per store and purchase mode."""

    __tablename__ = "winning_retailers"
    __table_args__ = (
        CheckConstraint("rank IN (1, 2)", name="rank_1_or_2"),
        CheckConstraint(
            "purchase_type IN ('auto', 'manual', 'semi_auto', 'unknown')",
            name="purchase_type_valid",
        ),
        CheckConstraint("win_count >= 1", name="win_count_positive"),
    )

    round: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("draws.round", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    rank: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    retailer_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("retailers.retailer_id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )
    purchase_type: Mapped[str] = mapped_column(String(16), primary_key=True)
    win_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    @classmethod
    def from_domain(cls, event: WinningRetailerEvent) -> Self:
        return cls(
            round=event.round,
            rank=event.rank,
            retailer_id=event.retailer_id,
            purchase_type=event.purchase_type,
            win_count=event.win_count,
        )

    def to_domain(self) -> WinningRetailerEvent:
        return WinningRetailerEvent(
            round=self.round,
            rank=self.rank,
            retailer_id=self.retailer_id,
            purchase_type=cast(PurchaseType, self.purchase_type),
            win_count=self.win_count,
        )


class PredictionRow(Base):
    """Pre-registered game sets for prospective evaluation."""

    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("round >= 1", name="round_positive"),
        UniqueConstraint("round", "label", name="uq_predictions_round_label"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    round: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    strategy: Mapped[str] = mapped_column(String(64), nullable=False)
    games: Mapped[list[list[int]]] = mapped_column(JSONB, nullable=False)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class AnalysisSnapshotRow(Base):
    """Pre-computed analytics payloads keyed by snapshot_key and draw round."""

    __tablename__ = "analysis_snapshots"
    __table_args__ = (CheckConstraint("as_of_round >= 1", name="as_of_round_positive"),)

    snapshot_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    as_of_round: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
