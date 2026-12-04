"""Pydantic schemas for Bond CRUD and CSV ingestion."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class HistoricalTransactionSchema(BaseModel):
    trade_date: date
    trade_price: float = Field(..., gt=0)
    trade_yield: float | None = None
    volume: float | None = Field(default=None, ge=0)
    is_synthetic: bool = False

    model_config = {"from_attributes": True}


class BondBase(BaseModel):
    bond_id: str = Field(..., min_length=1, max_length=64)
    issuer_name: str = Field(..., min_length=1, max_length=128)
    bond_type: str = Field(default="Corporate", max_length=64)
    face_value: float = Field(default=10000.0, gt=0)
    coupon_rate: float = Field(..., ge=0.0, le=1.0, description="Decimal coupon rate, e.g. 0.08 for 8%")
    coupon_frequency: str = Field(default="Semiannual")
    day_count: str = Field(default="Actual/Actual")
    issue_date: date
    maturity_date: date
    credit_rating: str = Field(default="BBB", max_length=16)
    currency: str = Field(default="INR", max_length=8)
    last_traded_price: float | None = Field(default=None, gt=0)
    last_traded_date: date | None = None
    yield_to_maturity: float | None = Field(default=None, ge=-0.2, le=1.5)
    market_reference_rate: float | None = Field(default=None, ge=-0.1, le=0.5)
    credit_spread: float | None = Field(default=None, ge=-0.05, le=0.5)
    liquidity_indicator: Literal["High", "Medium", "Low", "Illiquid"] = "Low"
    liquidity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_synthetic: bool = False
    data_source: str = "manual_entry"

    @model_validator(mode="after")
    def validate_dates_and_coupon(self) -> "BondBase":
        if self.maturity_date <= self.issue_date:
            raise ValueError("maturity_date must be strictly after issue_date.")
        if self.last_traded_date is not None and self.last_traded_date < self.issue_date:
            raise ValueError("last_traded_date cannot precede issue_date.")
        freq_norm = self.coupon_frequency.strip().lower()
        if freq_norm in {"0", "zero", "zero_coupon"} and self.coupon_rate != 0.0:
            raise ValueError("Zero-coupon bonds must have coupon_rate == 0.0.")
        if self.liquidity_score is None:
            liq_map = {"High": 0.85, "Medium": 0.60, "Low": 0.35, "Illiquid": 0.12}
            self.liquidity_score = liq_map.get(self.liquidity_indicator, 0.35)
        return self


class BondCreate(BondBase):
    transactions: list[HistoricalTransactionSchema] = Field(default_factory=list)


class BondUpdate(BaseModel):
    issuer_name: str | None = Field(default=None, min_length=1, max_length=128)
    bond_type: str | None = Field(default=None, max_length=64)
    face_value: float | None = Field(default=None, gt=0)
    coupon_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    coupon_frequency: str | None = None
    day_count: str | None = None
    issue_date: date | None = None
    maturity_date: date | None = None
    credit_rating: str | None = Field(default=None, max_length=16)
    currency: str | None = Field(default=None, max_length=8)
    last_traded_price: float | None = Field(default=None, gt=0)
    last_traded_date: date | None = None
    yield_to_maturity: float | None = Field(default=None, ge=-0.2, le=1.5)
    market_reference_rate: float | None = Field(default=None, ge=-0.1, le=0.5)
    credit_spread: float | None = Field(default=None, ge=-0.05, le=0.5)
    liquidity_indicator: Literal["High", "Medium", "Low", "Illiquid"] | None = None
    liquidity_score: float | None = Field(default=None, ge=0.0, le=1.0)


class BondResponse(BondBase):
    id: int
    created_at: datetime
    updated_at: datetime
    transactions: list[HistoricalTransactionSchema] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class BondListResponse(BaseModel):
    total: int
    synthetic_count: int
    bonds: list[BondResponse]


class CsvUploadResult(BaseModel):
    uploaded_count: int
    updated_count: int
    rejected_count: int
    errors: list[dict[str, str]]
    bonds: list[BondResponse]
