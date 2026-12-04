"""Deterministic cash-flow generation, discounting, and accrued interest."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from src.pricing.conventions import (
    CouponFrequency,
    DayCountConvention,
    period_fraction,
    year_fraction,
)
from src.pricing.schedule import CouponSchedule


@dataclass(frozen=True)
class CashFlowItem:
    """Single scheduled bond cash flow and its present value."""

    payment_date: date
    year_fraction: float
    coupon_amount: float
    principal_amount: float
    total_amount: float
    discount_rate: float
    discount_factor: float
    present_value: float


def interpolate_spot_rate(
    tenor_years: float,
    spot_curve: Sequence[tuple[float, float]],
) -> float:
    """Piecewise-linear interpolation on a sorted spot-rate curve with flat extrapolation."""
    if not spot_curve:
        raise ValueError("spot_curve must contain at least one (tenor_years, rate) point.")
    sorted_curve = sorted(spot_curve, key=lambda pt: pt[0])
    if tenor_years <= sorted_curve[0][0]:
        return float(sorted_curve[0][1])
    if tenor_years >= sorted_curve[-1][0]:
        return float(sorted_curve[-1][1])

    for i in range(len(sorted_curve) - 1):
        t0, r0 = sorted_curve[i]
        t1, r1 = sorted_curve[i + 1]
        if t0 <= tenor_years <= t1:
            if t1 == t0:
                return float(r0)
            weight = (tenor_years - t0) / (t1 - t0)
            return float(r0 + weight * (r1 - r0))
    return float(sorted_curve[-1][1])


def compute_discount_factor(
    rate: float,
    tenor_years: float,
    compounding_freq: int,
) -> float:
    """Compute periodic-compounded discount factor (1 + r / m)^(-m * t).

    Supports zero and negative rates as long as (1 + r / m) > 0.
    For zero-coupon bonds (compounding_freq == 0), uses bond-equivalent
    semiannual compounding (m = 2) if specified, or annual; here we standardize
    on m = 2 for zero-coupon compounding and document it explicitly.
    """
    if tenor_years <= 0.0:
        return 1.0
    m = compounding_freq if compounding_freq > 0 else 2
    base = 1.0 + rate / m
    if base <= 0.0:
        raise ValueError(
            f"Invalid discount rate {rate:.6f} for compounding frequency {m}: "
            "1 + rate/m must be strictly positive."
        )
    return float(base ** (-m * tenor_years))


def calculate_accrued_interest(
    face_value: float,
    coupon_rate: float,
    schedule: CouponSchedule,
    day_count: DayCountConvention,
) -> float:
    """Calculate accrued interest from prev_coupon_date to valuation_date."""
    if schedule.frequency == CouponFrequency.ZERO or coupon_rate == 0.0:
        return 0.0
    if schedule.valuation_date >= schedule.maturity_date:
        return 0.0
    if schedule.prev_coupon_date is None or schedule.next_coupon_date is None:
        return 0.0
    if schedule.valuation_date <= schedule.prev_coupon_date:
        return 0.0

    period_coupon = face_value * (coupon_rate / schedule.frequency.value)
    frac = period_fraction(
        schedule.prev_coupon_date,
        schedule.valuation_date,
        schedule.next_coupon_date,
        convention=day_count,
    )
    return float(period_coupon * frac)


def build_discounted_cash_flows(
    face_value: float,
    coupon_rate: float,
    schedule: CouponSchedule,
    day_count: DayCountConvention,
    flat_discount_rate: float | None = None,
    spot_curve: Sequence[tuple[float, float]] | None = None,
    spread_adjustment: float = 0.0,
) -> list[CashFlowItem]:
    """Generate all future cash flows and discount each to valuation_date."""
    if flat_discount_rate is None and not spot_curve:
        raise ValueError("Either flat_discount_rate or spot_curve must be provided.")

    items: list[CashFlowItem] = []
    freq_val = schedule.frequency.value
    period_coupon = (face_value * coupon_rate / freq_val) if freq_val > 0 else 0.0

    # For time-to-cash-flow under Actual/Actual or others:
    # Sum period-consistent year fractions from valuation_date so discounting aligns with
    # day-count convention and fractional first period.
    for cf_date in schedule.future_coupon_dates:
        t_years = year_fraction(
            schedule.valuation_date,
            cf_date,
            convention=day_count,
            ref_start=schedule.prev_coupon_date,
            ref_end=schedule.next_coupon_date if cf_date == schedule.next_coupon_date else None,
            frequency=freq_val if freq_val > 0 else 2,
        )
        # Ensure strictly non-negative tenor for numerical stability
        t_years = max(t_years, 0.0)

        is_maturity = cf_date == schedule.maturity_date
        coupon_amt = period_coupon if freq_val > 0 else 0.0
        principal_amt = face_value if is_maturity else 0.0
        total_amt = coupon_amt + principal_amt

        if spot_curve:
            base_rate = interpolate_spot_rate(t_years, spot_curve)
            disc_rate = base_rate + spread_adjustment
        else:
            disc_rate = float(flat_discount_rate) + spread_adjustment  # type: ignore[arg-type]

        df = compute_discount_factor(
            rate=disc_rate,
            tenor_years=t_years,
            compounding_freq=freq_val,
        )
        pv = total_amt * df
        items.append(
            CashFlowItem(
                payment_date=cf_date,
                year_fraction=float(t_years),
                coupon_amount=float(coupon_amt),
                principal_amount=float(principal_amt),
                total_amount=float(total_amt),
                discount_rate=float(disc_rate),
                discount_factor=float(df),
                present_value=float(pv),
            )
        )
    return items
