"""Deterministic financial bond pricing engine package."""

from src.pricing.cashflows import CashFlowItem, calculate_accrued_interest, interpolate_spot_rate
from src.pricing.conventions import CouponFrequency, DayCountConvention, period_fraction, year_fraction
from src.pricing.pricer import (
    BondPricingInput,
    BondPricingResult,
    MissingMarketRateError,
    price_bond,
    solve_ytm,
    verify_with_quantlib,
)
from src.pricing.schedule import CouponSchedule, InvalidScheduleError, generate_coupon_schedule

__all__ = [
    "BondPricingInput",
    "BondPricingResult",
    "CashFlowItem",
    "CouponFrequency",
    "CouponSchedule",
    "DayCountConvention",
    "InvalidScheduleError",
    "MissingMarketRateError",
    "calculate_accrued_interest",
    "generate_coupon_schedule",
    "interpolate_spot_rate",
    "period_fraction",
    "price_bond",
    "solve_ytm",
    "verify_with_quantlib",
    "year_fraction",
]
