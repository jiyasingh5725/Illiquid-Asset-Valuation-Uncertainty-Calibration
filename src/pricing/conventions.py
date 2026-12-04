"""Day-count conventions and coupon frequency definitions."""

from __future__ import annotations

import calendar
from datetime import date
from enum import Enum


class DayCountConvention(str, Enum):
    """Supported fixed-income day-count conventions."""

    ACT_ACT = "Actual/Actual"
    THIRTY_360 = "30/360"
    ACT_365 = "Actual/365"

    @classmethod
    def parse(cls, value: str | "DayCountConvention") -> "DayCountConvention":
        if isinstance(value, cls):
            return value
        normalized = str(value).strip().upper().replace(" ", "")
        mapping = {
            "ACTUAL/ACTUAL": cls.ACT_ACT,
            "ACT/ACT": cls.ACT_ACT,
            "ACT_ACT": cls.ACT_ACT,
            "ACTUAL/ACTUAL(ICMA)": cls.ACT_ACT,
            "30/360": cls.THIRTY_360,
            "30_360": cls.THIRTY_360,
            "THIRTY_360": cls.THIRTY_360,
            "ACTUAL/365": cls.ACT_365,
            "ACT/365": cls.ACT_365,
            "ACT_365": cls.ACT_365,
            "ACTUAL/365F": cls.ACT_365,
        }
        if normalized not in mapping:
            raise ValueError(
                f"Unsupported day-count convention '{value}'. "
                f"Supported: Actual/Actual, 30/360, Actual/365."
            )
        return mapping[normalized]


class CouponFrequency(int, Enum):
    """Supported coupon payment frequencies per year."""

    ZERO = 0
    ANNUAL = 1
    SEMIANNUAL = 2
    QUARTERLY = 4

    @classmethod
    def parse(cls, value: int | str | "CouponFrequency") -> "CouponFrequency":
        if isinstance(value, cls):
            return value
        if isinstance(value, int):
            try:
                return cls(value)
            except ValueError as exc:
                raise ValueError(
                    f"Unsupported numeric coupon frequency '{value}'. Use 0, 1, 2, or 4."
                ) from exc
        normalized = str(value).strip().lower().replace("-", "").replace("_", "").replace(" ", "")
        mapping = {
            "0": cls.ZERO,
            "zero": cls.ZERO,
            "zerocoupon": cls.ZERO,
            "none": cls.ZERO,
            "1": cls.ANNUAL,
            "annual": cls.ANNUAL,
            "annually": cls.ANNUAL,
            "yearly": cls.ANNUAL,
            "2": cls.SEMIANNUAL,
            "semiannual": cls.SEMIANNUAL,
            "semiannually": cls.SEMIANNUAL,
            "halfyearly": cls.SEMIANNUAL,
            "4": cls.QUARTERLY,
            "quarterly": cls.QUARTERLY,
        }
        if normalized not in mapping:
            raise ValueError(
                f"Unsupported coupon frequency '{value}'. "
                f"Supported: Zero (0), Annual (1), Semiannual (2), Quarterly (4)."
            )
        return mapping[normalized]


def _is_leap_year(year: int) -> bool:
    return calendar.isleap(year)


def _year_fraction_act_act_isda(start_date: date, end_date: date) -> float:
    """Actual/Actual ISDA day-count fraction across calendar years."""
    if start_date == end_date:
        return 0.0
    if start_date > end_date:
        return -_year_fraction_act_act_isda(end_date, start_date)

    if start_date.year == end_date.year:
        denom = 366.0 if _is_leap_year(start_date.year) else 365.0
        return (end_date - start_date).days / denom

    total = 0.0
    # First partial year
    end_of_first = date(start_date.year + 1, 1, 1)
    denom_first = 366.0 if _is_leap_year(start_date.year) else 365.0
    total += (end_of_first - start_date).days / denom_first

    # Full intermediate years
    for yr in range(start_date.year + 1, end_date.year):
        total += 1.0

    # Final partial year
    start_of_last = date(end_date.year, 1, 1)
    denom_last = 366.0 if _is_leap_year(end_date.year) else 365.0
    total += (end_date - start_of_last).days / denom_last
    return total


def year_fraction(
    start_date: date,
    end_date: date,
    convention: DayCountConvention | str = DayCountConvention.ACT_ACT,
    ref_start: date | None = None,
    ref_end: date | None = None,
    frequency: int | None = None,
) -> float:
    """Calculate the year fraction between two dates under the chosen convention."""
    conv = DayCountConvention.parse(convention)
    if start_date == end_date:
        return 0.0
    if start_date > end_date:
        return -year_fraction(
            end_date,
            start_date,
            conv,
            ref_start=ref_start,
            ref_end=ref_end,
            frequency=frequency,
        )

    if conv == DayCountConvention.ACT_365:
        return (end_date - start_date).days / 365.0

    if conv == DayCountConvention.THIRTY_360:
        d1 = min(start_date.day, 30)
        d2 = min(end_date.day, 30) if d1 == 30 else end_date.day
        days_360 = (
            360 * (end_date.year - start_date.year)
            + 30 * (end_date.month - start_date.month)
            + (d2 - d1)
        )
        return days_360 / 360.0

    # Actual/Actual
    if (
        ref_start is not None
        and ref_end is not None
        and frequency is not None
        and frequency > 0
        and ref_end > ref_start
    ):
        # ICMA period-based Actual/Actual when coupon period boundaries are supplied
        period_days = (ref_end - ref_start).days
        return ((end_date - start_date).days / period_days) / float(frequency)

    return _year_fraction_act_act_isda(start_date, end_date)


def period_fraction(
    prev_date: date,
    valuation_date: date,
    next_date: date,
    convention: DayCountConvention | str = DayCountConvention.ACT_ACT,
) -> float:
    """Fraction of the current coupon period elapsed from prev_date to valuation_date."""
    if valuation_date <= prev_date:
        return 0.0
    if valuation_date >= next_date:
        return 1.0

    conv = DayCountConvention.parse(convention)
    if conv == DayCountConvention.ACT_ACT:
        denom = (next_date - prev_date).days
        return (valuation_date - prev_date).days / denom if denom > 0 else 0.0

    elapsed = year_fraction(prev_date, valuation_date, conv)
    total_period = year_fraction(prev_date, next_date, conv)
    if total_period <= 0.0:
        return 0.0
    return max(0.0, min(1.0, elapsed / total_period))
