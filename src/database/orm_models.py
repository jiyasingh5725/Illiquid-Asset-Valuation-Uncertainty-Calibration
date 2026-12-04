"""SQLAlchemy ORM models for bonds, historical transactions, and valuation records."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BondORM(Base):
    """Fixed-income instrument metadata and latest market observations."""

    __tablename__ = "bonds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    issuer_name: Mapped[str] = mapped_column(String(128), nullable=False)
    bond_type: Mapped[str] = mapped_column(String(64), nullable=False, default="Corporate")
    face_value: Mapped[float] = mapped_column(Float, nullable=False, default=10000.0)
    coupon_rate: Mapped[float] = mapped_column(Float, nullable=False)
    coupon_frequency: Mapped[str] = mapped_column(String(32), nullable=False, default="Semiannual")
    day_count: Mapped[str] = mapped_column(String(32), nullable=False, default="Actual/Actual")
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    credit_rating: Mapped[str] = mapped_column(String(16), nullable=False, default="BBB")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")

    last_traded_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_traded_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    yield_to_maturity: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_reference_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    credit_spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    liquidity_indicator: Mapped[str] = mapped_column(String(32), nullable=False, default="Low")
    liquidity_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.35)

    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="manual_entry")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    transactions: Mapped[list["HistoricalTransactionORM"]] = relationship(
        back_populates="bond",
        cascade="all, delete-orphan",
        order_by="HistoricalTransactionORM.trade_date.desc()",
    )


class HistoricalTransactionORM(Base):
    """Historical trade observations linked to a bond."""

    __tablename__ = "historical_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("bonds.bond_id", ondelete="CASCADE"), index=True, nullable=False
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    trade_price: Mapped[float] = mapped_column(Float, nullable=False)
    trade_yield: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    bond: Mapped[BondORM] = relationship(back_populates="transactions")


class ValuationRecordORM(Base):
    """Persisted valuation report snapshot for auditability and dashboard history."""

    __tablename__ = "valuation_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    valuation_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    bond_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    issuer_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    face_value: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_fair_value: Mapped[float] = mapped_column(Float, nullable=False)
    theoretical_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    interval_90_lower: Mapped[float] = mapped_column(Float, nullable=False)
    interval_90_upper: Mapped[float] = mapped_column(Float, nullable=False)
    interval_95_lower: Mapped[float] = mapped_column(Float, nullable=False)
    interval_95_upper: Mapped[float] = mapped_column(Float, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    calibration_status: Mapped[str] = mapped_column(String(32), nullable=False)
    ood_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    report_json: Mapped[str] = mapped_column(Text, nullable=False)
