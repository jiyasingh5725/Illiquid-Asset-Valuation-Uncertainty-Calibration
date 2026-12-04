"""Unit, edge-case, and mathematical invariant tests for the financial pricing engine."""

from __future__ import annotations

from datetime import date

import pytest

from src.pricing import (
    BondPricingInput,
    CouponFrequency,
    DayCountConvention,
    InvalidScheduleError,
    MissingMarketRateError,
    generate_coupon_schedule,
    price_bond,
    solve_ytm,
    verify_with_quantlib,
    year_fraction,
)


def test_par_bond_prices_at_face_value_on_coupon_date():
    """A bond priced at YTM == coupon_rate on a coupon date must price at par."""
    inp = BondPricingInput(
        face_value=10000.0,
        coupon_rate=0.08,
        coupon_frequency="Semiannual",
        day_count="30/360",
        issue_date=date(2024, 1, 15),
        maturity_date=date(2029, 1, 15),
        valuation_date=date(2026, 1, 15),
        yield_to_maturity=0.08,
    )
    res = price_bond(inp)
    assert res.accrued_interest == pytest.approx(0.0, abs=1e-9)
    assert res.clean_price == pytest.approx(10000.0, abs=1e-6)
    assert res.dirty_price == pytest.approx(10000.0, abs=1e-6)


def test_coupon_schedule_generation_frequencies():
    sched_semi = generate_coupon_schedule(date(2024, 1, 15), date(2026, 1, 15), date(2024, 1, 15), "Semiannual")
    sched_qtr = generate_coupon_schedule(date(2024, 1, 15), date(2026, 1, 15), date(2024, 1, 15), "Quarterly")
    sched_ann = generate_coupon_schedule(date(2024, 1, 15), date(2026, 1, 15), date(2024, 1, 15), "Annual")
    assert len(sched_semi.future_coupon_dates) == 4
    assert len(sched_qtr.future_coupon_dates) == 8
    assert len(sched_ann.future_coupon_dates) == 2


def test_day_count_conventions_and_leap_year():
    d1 = date(2024, 1, 1)  # 2024 is leap year
    d2 = date(2024, 7, 1)
    yf_act_act = year_fraction(d1, d2, DayCountConvention.ACT_ACT)
    yf_30_360 = year_fraction(d1, d2, DayCountConvention.THIRTY_360)
    yf_act_365 = year_fraction(d1, d2, DayCountConvention.ACT_365)

    assert yf_act_act == pytest.approx(182.0 / 366.0, abs=1e-9)
    assert yf_30_360 == pytest.approx(180.0 / 360.0, abs=1e-9)
    assert yf_act_365 == pytest.approx(182.0 / 365.0, abs=1e-9)


@pytest.mark.parametrize("conv", ["Actual/Actual", "30/360", "Actual/365"])
def test_invariant_dirty_equals_clean_plus_accrued(conv: str):
    """Invariant: Dirty price == Clean price + Accrued interest under every convention."""
    inp = BondPricingInput(
        face_value=10000.0,
        coupon_rate=0.085,
        coupon_frequency="Semiannual",
        day_count=conv,
        issue_date=date(2023, 3, 15),
        maturity_date=date(2030, 3, 15),
        valuation_date=date(2026, 5, 20),
        yield_to_maturity=0.079,
    )
    res = price_bond(inp)
    assert res.dirty_price == pytest.approx(res.clean_price + res.accrued_interest, abs=1e-9)
    assert res.dirty_price == pytest.approx(sum(cf.present_value for cf in res.cash_flows), abs=1e-9)


def test_invariant_monotonic_price_wrt_discount_rate():
    """Invariant: Increasing discount rate must not increase fixed-rate bond price."""
    rates = [-0.005, 0.0, 0.03, 0.06, 0.09, 0.14]
    prices = [
        price_bond(
            BondPricingInput(
                face_value=10000.0,
                coupon_rate=0.075,
                coupon_frequency="Semiannual",
                day_count="30/360",
                issue_date=date(2023, 1, 1),
                maturity_date=date(2030, 1, 1),
                valuation_date=date(2026, 4, 1),
                yield_to_maturity=r,
            )
        ).dirty_price
        for r in rates
    ]
    for i in range(len(prices) - 1):
        assert prices[i] > prices[i + 1]


def test_invariant_determinism():
    inp = BondPricingInput(
        face_value=10000.0,
        coupon_rate=0.08,
        coupon_frequency="Quarterly",
        day_count="Actual/365",
        issue_date=date(2024, 2, 1),
        maturity_date=date(2029, 2, 1),
        valuation_date=date(2026, 6, 15),
        market_reference_rate=0.068,
        credit_spread=0.015,
    )
    assert price_bond(inp) == price_bond(inp)


def test_zero_coupon_and_ytm_solver_and_quantlib_crosscheck():
    inp = BondPricingInput(
        face_value=10000.0,
        coupon_rate=0.0,
        coupon_frequency=CouponFrequency.ZERO,
        day_count="Actual/Actual",
        issue_date=date(2024, 1, 1),
        maturity_date=date(2029, 1, 1),
        valuation_date=date(2026, 1, 1),
        yield_to_maturity=0.072,
    )
    res = price_bond(inp)
    assert res.accrued_interest == 0.0
    assert len(res.cash_flows) == 1
    assert res.clean_price < 10000.0

    solved_y = solve_ytm(
        target_clean_price=res.clean_price,
        face_value=10000.0,
        coupon_rate=0.0,
        coupon_frequency=0,
        issue_date=date(2024, 1, 1),
        maturity_date=date(2029, 1, 1),
        valuation_date=date(2026, 1, 1),
        day_count="Actual/Actual",
    )
    assert solved_y == pytest.approx(0.072, abs=1e-6)

    # QuantLib cross-check on standard semiannual fixed-rate bond
    fixed_inp = BondPricingInput(
        face_value=10000.0,
        coupon_rate=0.08,
        coupon_frequency="Semiannual",
        day_count="Actual/365",
        issue_date=date(2024, 1, 15),
        maturity_date=date(2029, 1, 15),
        valuation_date=date(2026, 1, 15),
        yield_to_maturity=0.085,
    )
    our_res = price_bond(fixed_inp)
    ql_res = verify_with_quantlib(fixed_inp)
    if ql_res is not None:
        assert our_res.clean_price == pytest.approx(ql_res["quantlib_clean_price"], abs=2.5)


def test_spot_curve_discounting_and_spread_adjustment():
    curve = [(1.0, 0.060), (3.0, 0.065), (5.0, 0.070), (10.0, 0.074)]
    res_no_spread = price_bond(
        BondPricingInput(
            face_value=10000.0,
            coupon_rate=0.08,
            coupon_frequency="Annual",
            day_count="Actual/365",
            issue_date=date(2024, 1, 1),
            maturity_date=date(2029, 1, 1),
            valuation_date=date(2026, 1, 1),
            spot_curve=curve,
            credit_spread=0.0,
        )
    )
    res_with_spread = price_bond(
        BondPricingInput(
            face_value=10000.0,
            coupon_rate=0.08,
            coupon_frequency="Annual",
            day_count="Actual/365",
            issue_date=date(2024, 1, 1),
            maturity_date=date(2029, 1, 1),
            valuation_date=date(2026, 1, 1),
            spot_curve=curve,
            credit_spread=0.02,
        )
    )
    assert res_no_spread.pricing_method == "discount_curve"
    assert res_with_spread.clean_price < res_no_spread.clean_price


def test_edge_cases_matured_invalid_dates_missing_rates():
    # Matured bond
    matured = price_bond(
        BondPricingInput(
            face_value=10000.0,
            coupon_rate=0.07,
            coupon_frequency="Annual",
            issue_date=date(2020, 1, 1),
            maturity_date=date(2025, 1, 1),
            valuation_date=date(2026, 1, 1),
            yield_to_maturity=0.07,
        )
    )
    assert matured.is_matured is True
    assert matured.clean_price == 0.0

    # Invalid maturity <= issue
    with pytest.raises(InvalidScheduleError):
        price_bond(
            BondPricingInput(
                face_value=10000.0,
                coupon_rate=0.08,
                coupon_frequency="Annual",
                issue_date=date(2026, 1, 1),
                maturity_date=date(2025, 1, 1),
                valuation_date=date(2026, 1, 1),
                yield_to_maturity=0.08,
            )
        )

    # Missing market rate inputs must raise MissingMarketRateError rather than guessing
    with pytest.raises(MissingMarketRateError):
        price_bond(
            BondPricingInput(
                face_value=10000.0,
                coupon_rate=0.08,
                coupon_frequency="Annual",
                issue_date=date(2024, 1, 1),
                maturity_date=date(2029, 1, 1),
                valuation_date=date(2026, 1, 1),
            )
        )
