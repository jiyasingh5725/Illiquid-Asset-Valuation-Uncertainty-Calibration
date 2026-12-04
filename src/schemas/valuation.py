"""Pydantic schemas for single valuation, batch valuation, and structured valuation report."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator


class ValuationRequest(BaseModel):
    """Input payload for calculating a bond valuation and uncertainty report."""

    bond_id: str | None = None
    issuer_name: str = "Custom Fixed-Income Issuer"
    bond_type: str = "Corporate"
    face_value: float = Field(default=10000.0, gt=0)
    coupon_rate: float = Field(default=0.08, ge=0.0, le=1.0)
    coupon_frequency: str = "Semiannual"
    day_count: str = "Actual/Actual"
    issue_date: date | None = None
    maturity_date: date | None = None
    valuation_date: date | None = None
    credit_rating: str = "AA"
    currency: str = "INR"
    last_traded_price: float | None = Field(default=None, gt=0)
    last_traded_date: date | None = None
    yield_to_maturity: float | None = Field(default=None, ge=-0.2, le=1.5)
    market_reference_rate: float | None = Field(default=None, ge=-0.1, le=0.5)
    credit_spread: float | None = Field(default=None, ge=-0.05, le=0.5)
    liquidity_indicator: str = "Low"
    liquidity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    num_historical_trades: int = Field(default=0, ge=0)
    spot_curve: list[tuple[float, float]] | None = None
    save_report: bool = True

    @model_validator(mode="after")
    def check_dates(self) -> "ValuationRequest":
        if self.issue_date and self.maturity_date and self.maturity_date <= self.issue_date:
            raise ValueError("maturity_date must be strictly after issue_date.")
        return self


class BatchBondItem(ValuationRequest):
    quantity: float = Field(default=1.0, gt=0)


class BatchValuationRequest(BaseModel):
    valuation_date: date | None = None
    bond_ids: list[str] | None = None
    bonds: list[BatchBondItem] | None = None


class CashFlowScheduleRow(BaseModel):
    payment_date: str
    year_fraction: float
    coupon_amount: float
    principal_amount: float
    total_amount: float
    discount_rate: float
    discount_factor: float
    present_value: float


class ValuationReportResponse(BaseModel):
    """Full structured BONDIQ – VALUATION REPORT (Sections A through G)."""

    valuation_id: str
    generated_at: datetime
    valuation_date: date
    is_synthetic_input: bool
    currency: str

    # A. Estimated Fair Value
    estimated_fair_value: float
    face_value: float
    estimated_price_pct: float

    # B. Prediction Intervals
    interval_90_lower: float
    interval_90_upper: float
    interval_90_width: float
    interval_95_lower: float
    interval_95_upper: float
    interval_95_width: float
    quantile_median_price: float
    quantile_90_interval: tuple[float, float]
    quantile_95_interval: tuple[float, float]

    # C. Bond Information
    bond_info: dict[str, Any]

    # D. Uncertainty Analysis
    uncertainty_analysis: dict[str, Any]

    # E. Model Explanation
    model_explanation: dict[str, Any]

    # F. Financial Valuation
    financial_valuation: dict[str, Any]

    # G. Model Performance
    model_performance: dict[str, Any]


class PortfolioBondSummary(BaseModel):
    bond_id: str
    issuer_name: str
    bond_type: str
    credit_rating: str
    currency: str
    quantity: float
    face_value: float
    estimated_fair_value: float
    position_value: float
    interval_90_lower: float
    interval_90_upper: float
    interval_95_lower: float
    interval_95_upper: float
    interval_95_width: float
    data_sufficiency: str
    ood_flag: bool
    liquidity_indicator: str
    valuation_id: str


class BatchValuationResponse(BaseModel):
    generated_at: datetime
    valuation_date: date
    portfolio_summary: dict[str, Any]
    items: list[PortfolioBondSummary]
    distribution_buckets: list[dict[str, Any]]
