"""Coupon payment schedule generation and date validation."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date

from src.pricing.conventions import CouponFrequency


class InvalidScheduleError(ValueError):
    """Raised when bond dates or coupon frequency form an invalid schedule."""


@dataclass(frozen=True)
class CouponSchedule:
    """Generated coupon schedule relative to a valuation date."""

    issue_date: date
    maturity_date: date
    valuation_date: date
    frequency: CouponFrequency
    all_coupon_dates: tuple[date, ...]
    future_coupon_dates: tuple[date, ...]
    prev_coupon_date: date | None
    next_coupon_date: date | None


def _subtract_months(anchor: date, months: int, target_day: int) -> date:
    """Subtract calendar months from anchor, preserving end-of-month clamping."""
    total_months = anchor.year * 12 + (anchor.month - 1) - months
    new_year = total_months // 12
    new_month = total_months % 12 + 1
    last_day = calendar.monthrange(new_year, new_month)[1]
    return date(new_year, new_month, min(target_day, last_day))


def generate_coupon_schedule(
    issue_date: date,
    maturity_date: date,
    valuation_date: date,
    frequency: int | str | CouponFrequency,
) -> CouponSchedule:
    """Generate a deterministic backward coupon schedule from maturity_date to issue_date."""
    if issue_date >= maturity_date:
        raise InvalidScheduleError(
            f"maturity_date ({maturity_date}) must be strictly after issue_date ({issue_date})."
        )
    if valuation_date < issue_date:
        raise InvalidScheduleError(
            f"valuation_date ({valuation_date}) cannot be earlier than issue_date ({issue_date})."
        )

    freq = CouponFrequency.parse(frequency)

    if freq == CouponFrequency.ZERO:
        all_dates = (maturity_date,)
        future_dates = (maturity_date,) if maturity_date > valuation_date else ()
        return CouponSchedule(
            issue_date=issue_date,
            maturity_date=maturity_date,
            valuation_date=valuation_date,
            frequency=freq,
            all_coupon_dates=all_dates,
            future_coupon_dates=future_dates,
            prev_coupon_date=issue_date if valuation_date < maturity_date else maturity_date,
            next_coupon_date=maturity_date if valuation_date < maturity_date else None,
        )

    step_months = 12 // freq.value
    dates_rev: list[date] = [maturity_date]
    anchor_day = maturity_date.day
    step = 1
    while True:
        candidate = _subtract_months(maturity_date, step * step_months, anchor_day)
        if candidate <= issue_date:
            break
        dates_rev.append(candidate)
        step += 1

    all_dates_list = list(reversed(dates_rev))
    all_dates = tuple(all_dates_list)
    future_dates = tuple(d for d in all_dates if d > valuation_date)

    # Identify surrounding period boundaries for accrued interest
    past_or_current = [d for d in all_dates if d <= valuation_date]
    prev_coupon = past_or_current[-1] if past_or_current else issue_date
    next_coupon = future_dates[0] if future_dates else None

    return CouponSchedule(
        issue_date=issue_date,
        maturity_date=maturity_date,
        valuation_date=valuation_date,
        frequency=freq,
        all_coupon_dates=all_dates,
        future_coupon_dates=future_dates,
        prev_coupon_date=prev_coupon,
        next_coupon_date=next_coupon,
    )
