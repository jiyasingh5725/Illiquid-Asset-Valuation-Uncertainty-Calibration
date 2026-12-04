"""Deterministic fixed-income bond pricing engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Sequence

from scipy.optimize import brentq

from src.pricing.cashflows import (
    CashFlowItem,
    build_discounted_cash_flows,
    calculate_accrued_interest,
)
from src.pricing.conventions import CouponFrequency, DayCountConvention
from src.pricing.schedule import CouponSchedule, generate_coupon_schedule


class MissingMarketRateError(ValueError):
    """Raised when required discounting rate inputs are missing."""


@dataclass(frozen=True)
class BondPricingInput:
    """Deterministic inputs required to value a fixed-rate or zero-coupon bond."""

    face_value: float
    coupon_rate: float  # decimal, e.g., 0.08 for 8%
    coupon_frequency: int | str | CouponFrequency
    issue_date: date
    maturity_date: date
    valuation_date: date
    day_count: str | DayCountConvention = DayCountConvention.ACT_ACT
    yield_to_maturity: float | None = None  # decimal
    market_reference_rate: float | None = None  # decimal
    credit_spread: float | None = None  # decimal
    spot_curve: Sequence[tuple[float, float]] | None = None


@dataclass(frozen=True)
class BondPricingResult:
    """Full deterministic valuation breakdown."""

    clean_price: float
    dirty_price: float
    accrued_interest: float
    price_pct_of_face: float
    discount_rate_used: float | None
    pricing_method: str
    macaulay_duration: float
    modified_duration: float
    dv01: float
    convexity: float
    is_matured: bool
    cash_flows: tuple[CashFlowItem, ...]
    assumptions_used: tuple[str, ...] = field(default_factory=tuple)


def _validate_inputs(inp: BondPricingInput) -> tuple[CouponFrequency, DayCountConvention]:
    if inp.face_value <= 0:
        raise ValueError(f"face_value must be positive, got {inp.face_value}.")
    if inp.coupon_rate < 0:
        raise ValueError(f"coupon_rate cannot be negative, got {inp.coupon_rate}.")
    freq = CouponFrequency.parse(inp.coupon_frequency)
    conv = DayCountConvention.parse(inp.day_count)
    if freq == CouponFrequency.ZERO and inp.coupon_rate != 0.0:
        raise ValueError(
            "Zero-coupon frequency requires coupon_rate == 0.0, "
            f"got {inp.coupon_rate}."
        )
    return freq, conv


def price_bond(inp: BondPricingInput, allow_matured: bool = True) -> BondPricingResult:
    """Price a bond deterministically from discounted future cash flows."""
    freq, conv = _validate_inputs(inp)
    schedule: CouponSchedule = generate_coupon_schedule(
        issue_date=inp.issue_date,
        maturity_date=inp.maturity_date,
        valuation_date=inp.valuation_date,
        frequency=freq,
    )

    assumptions: list[str] = [
        f"Day-count convention: {conv.value}",
        f"Coupon frequency: {freq.name} ({freq.value}/yr)",
        f"Compounding convention: periodic at {freq.value if freq.value > 0 else 2}/yr",
    ]

    # Matured bond handling
    if inp.valuation_date >= inp.maturity_date:
        if not allow_matured:
            raise ValueError(
                f"Bond matured on {inp.maturity_date} (valuation_date={inp.valuation_date})."
            )
        assumptions.append(
            "Bond has reached or passed maturity; remaining future cash flows are zero."
        )
        return BondPricingResult(
            clean_price=0.0,
            dirty_price=0.0,
            accrued_interest=0.0,
            price_pct_of_face=0.0,
            discount_rate_used=None,
            pricing_method="matured",
            macaulay_duration=0.0,
            modified_duration=0.0,
            dv01=0.0,
            convexity=0.0,
            is_matured=True,
            cash_flows=(),
            assumptions_used=tuple(assumptions),
        )

    # Determine explicit discounting source — never invent arbitrary rates silently
    flat_rate: float | None = None
    spread_adj: float = 0.0
    spot_curve = inp.spot_curve
    pricing_method: str

    if spot_curve:
        pricing_method = "discount_curve"
        spread_adj = float(inp.credit_spread) if inp.credit_spread is not None else 0.0
        if inp.credit_spread is None:
            assumptions.append(
                "Discount curve pricing with 0.00 bps explicit credit spread (credit_spread not provided)."
            )
        else:
            assumptions.append(
                f"Discount curve pricing with explicit credit spread adjustment of {spread_adj * 10000:.1f} bps."
            )
    elif inp.yield_to_maturity is not None:
        pricing_method = "ytm"
        flat_rate = float(inp.yield_to_maturity)
        spread_adj = 0.0
        assumptions.append(
            f"YTM-based flat discounting at explicit yield_to_maturity={flat_rate * 100:.4f}%."
        )
    elif inp.market_reference_rate is not None:
        pricing_method = "reference_plus_spread"
        flat_rate = float(inp.market_reference_rate)
        if inp.credit_spread is not None:
            spread_adj = float(inp.credit_spread)
            assumptions.append(
                f"Discounted using market_reference_rate={flat_rate * 100:.4f}% + "
                f"credit_spread={spread_adj * 10000:.1f} bps."
            )
        else:
            spread_adj = 0.0
            assumptions.append(
                f"Discounted using market_reference_rate={flat_rate * 100:.4f}% with "
                "explicitly assumed 0.0 bps credit spread (credit_spread missing)."
            )
    else:
        raise MissingMarketRateError(
            "Cannot compute deterministic bond price without a discount rate. "
            "Provide yield_to_maturity, spot_curve, or market_reference_rate."
        )

    cash_flows = build_discounted_cash_flows(
        face_value=inp.face_value,
        coupon_rate=inp.coupon_rate,
        schedule=schedule,
        day_count=conv,
        flat_discount_rate=flat_rate,
        spot_curve=spot_curve,
        spread_adjustment=spread_adj,
    )

    dirty_price = float(sum(cf.present_value for cf in cash_flows))
    accrued = calculate_accrued_interest(
        face_value=inp.face_value,
        coupon_rate=inp.coupon_rate,
        schedule=schedule,
        day_count=conv,
    )
    clean_price = float(dirty_price - accrued)
    price_pct = float((clean_price / inp.face_value) * 100.0)

    # Risk sensitivities (Macaulay duration, Modified duration, DV01, Convexity)
    if dirty_price > 0.0:
        mac_dur = sum(cf.year_fraction * cf.present_value for cf in cash_flows) / dirty_price
        eff_rate = (
            (flat_rate + spread_adj)
            if flat_rate is not None
            else cash_flows[-1].discount_rate
        )
        m_comp = freq.value if freq.value > 0 else 2
        mod_dur = mac_dur / (1.0 + eff_rate / m_comp) if (1.0 + eff_rate / m_comp) > 0 else mac_dur
        dv01 = dirty_price * mod_dur * 0.0001
        convexity = (
            sum(
                cf.present_value * cf.year_fraction * (cf.year_fraction + 1.0 / m_comp)
                for cf in cash_flows
            )
            / (dirty_price * ((1.0 + eff_rate / m_comp) ** 2))
            if (1.0 + eff_rate / m_comp) > 0
            else 0.0
        )
        disc_used = eff_rate
    else:
        mac_dur = mod_dur = dv01 = convexity = 0.0
        disc_used = None

    return BondPricingResult(
        clean_price=clean_price,
        dirty_price=dirty_price,
        accrued_interest=accrued,
        price_pct_of_face=price_pct,
        discount_rate_used=disc_used,
        pricing_method=pricing_method,
        macaulay_duration=float(mac_dur),
        modified_duration=float(mod_dur),
        dv01=float(dv01),
        convexity=float(convexity),
        is_matured=False,
        cash_flows=tuple(cash_flows),
        assumptions_used=tuple(assumptions),
    )


def solve_ytm(
    target_clean_price: float,
    face_value: float,
    coupon_rate: float,
    coupon_frequency: int | str | CouponFrequency,
    issue_date: date,
    maturity_date: date,
    valuation_date: date,
    day_count: str | DayCountConvention = DayCountConvention.ACT_ACT,
) -> float:
    """Solve for the implied yield-to-maturity given a clean market price."""
    if target_clean_price <= 0:
        raise ValueError(f"target_clean_price must be positive, got {target_clean_price}.")

    def objective(y: float) -> float:
        res = price_bond(
            BondPricingInput(
                face_value=face_value,
                coupon_rate=coupon_rate,
                coupon_frequency=coupon_frequency,
                issue_date=issue_date,
                maturity_date=maturity_date,
                valuation_date=valuation_date,
                day_count=day_count,
                yield_to_maturity=y,
            )
        )
        return res.clean_price - target_clean_price

    freq = CouponFrequency.parse(coupon_frequency)
    m = freq.value if freq.value > 0 else 2
    low = max(-0.40, -m + 0.01)
    high = 2.00
    return float(brentq(objective, low, high, xtol=1e-10, maxiter=200))


def verify_with_quantlib(inp: BondPricingInput) -> dict[str, float] | None:
    """Cross-check pricing against QuantLib-Python when installed and flat YTM is supplied."""
    try:
        import QuantLib as ql  # type: ignore
    except ImportError:
        return None

    if inp.yield_to_maturity is None or inp.valuation_date >= inp.maturity_date:
        return None

    freq = CouponFrequency.parse(inp.coupon_frequency)
    conv = DayCountConvention.parse(inp.day_count)

    ql_issue = ql.Date(inp.issue_date.day, inp.issue_date.month, inp.issue_date.year)
    ql_mat = ql.Date(inp.maturity_date.day, inp.maturity_date.month, inp.maturity_date.year)
    ql_val = ql.Date(inp.valuation_date.day, inp.valuation_date.month, inp.valuation_date.year)
    ql.Settings.instance().evaluationDate = ql_val

    dc_map = {
        DayCountConvention.ACT_ACT: ql.ActualActual(ql.ActualActual.ISDA),
        DayCountConvention.THIRTY_360: ql.Thirty360(ql.Thirty360.BondBasis),
        DayCountConvention.ACT_365: ql.Actual365Fixed(),
    }
    ql_dc = dc_map[conv]

    if freq == CouponFrequency.ZERO:
        bond = ql.ZeroCouponBond(0, ql.NullCalendar(), inp.face_value, ql_mat)
        comp_freq = ql.Semiannual
    else:
        period_map = {
            CouponFrequency.ANNUAL: ql.Period(ql.Annual),
            CouponFrequency.SEMIANNUAL: ql.Period(ql.Semiannual),
            CouponFrequency.QUARTERLY: ql.Period(ql.Quarterly),
        }
        ql_freq_map = {
            CouponFrequency.ANNUAL: ql.Annual,
            CouponFrequency.SEMIANNUAL: ql.Semiannual,
            CouponFrequency.QUARTERLY: ql.Quarterly,
        }
        schedule = ql.Schedule(
            ql_issue,
            ql_mat,
            period_map[freq],
            ql.NullCalendar(),
            ql.Unadjusted,
            ql.Unadjusted,
            ql.DateGeneration.Backward,
            False,
        )
        bond = ql.FixedRateBond(0, inp.face_value, schedule, [inp.coupon_rate], ql_dc)
        comp_freq = ql_freq_map[freq]

    clean_per_100 = bond.cleanPrice(inp.yield_to_maturity, ql_dc, ql.Compounded, comp_freq, ql_val)
    dirty_per_100 = bond.dirtyPrice(inp.yield_to_maturity, ql_dc, ql.Compounded, comp_freq, ql_val)
    scale = inp.face_value / 100.0
    return {
        "quantlib_clean_price": float(clean_per_100 * scale),
        "quantlib_dirty_price": float(dirty_per_100 * scale),
    }
