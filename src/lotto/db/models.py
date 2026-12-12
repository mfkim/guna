"""SQLAlchemy ORM schema for Korean Lotto 6/45."""

from datetime import date, datetime
from typing import Self

from sqlalchemy import CheckConstraint, Date, DateTime, Integer, MetaData, SmallInteger, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from lotto.models import Draw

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
    """Immutable historical draw record stored in PostgreSQL."""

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
