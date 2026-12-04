"""Reproducible synthetic fixed-income dataset generator for BondIQ.

IMPORTANT: All generated records are explicitly tagged as synthetic simulated data
(`is_synthetic=True`, `data_source='synthetic_simulated'`). They use deterministic
cash-flow pricing with simulated rate/spread regimes, liquidity premia, and sparse
trade observations. They must never be presented as real market transactions.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.pricing import BondPricingInput, CouponFrequency, DayCountConvention, price_bond

DEFAULT_AS_OF_DATE = date(2026, 12, 4)

RATING_SPREAD_BPS: dict[str, float] = {
    "AAA": 25.0,
    "AA+": 45.0,
    "AA": 68.0,
    "AA-": 92.0,
    "A+": 118.0,
    "A": 148.0,
    "A-": 182.0,
    "BBB+": 225.0,
    "BBB": 275.0,
    "BBB-": 335.0,
    "BB+": 430.0,
    "BB": 520.0,
    "B": 690.0,
}

RATING_ORDINAL: dict[str, int] = {
    "AAA": 1,
    "AA+": 2,
    "AA": 3,
    "AA-": 4,
    "A+": 5,
    "A": 6,
    "A-": 7,
    "BBB+": 8,
    "BBB": 9,
    "BBB-": 10,
    "BB+": 11,
    "BB": 12,
    "B": 13,
}

BOND_TYPE_SPREAD_MULT: dict[str, float] = {
    "Government": 0.15,
    "Infrastructure": 0.90,
    "Financial": 1.05,
    "Corporate": 1.00,
    "Municipal": 0.80,
}

LIQUIDITY_LEVELS: list[tuple[str, tuple[float, float], tuple[int, int], tuple[int, int]]] = [
    # (label, score_range, days_since_trade_range, trade_count_range)
    ("High", (0.75, 0.96), (1, 18), (10, 28)),
    ("Medium", (0.48, 0.74), (15, 75), (4, 12)),
    ("Low", (0.22, 0.47), (65, 220), (1, 5)),
    ("Illiquid", (0.04, 0.21), (160, 520), (0, 2)),
]

ISSUER_POOLS: dict[str, list[str]] = {
    "Government": [
        "Republic Sovereign Treasury",
        "National Treasury Bills & Bonds",
        "State Development Sovereign",
        "Federal Infrastructure Sovereign",
    ],
    "Corporate": [
        "Apex Manufacturing Ltd",
        "Vanguard Energy Corp",
        "Meridian Telecom Holdings",
        "Helios Industrial Group",
        "Strata Logistics Corp",
        "Titan Materials Ltd",
        "Orion Pharmaceuticals",
        "Kestrel Chemicals Ltd",
    ],
    "Financial": [
        "Atlas Capital Finance",
        "Crestline Banking Corp",
        "Summit NBFC Holdings",
        "Horizon Housing Finance",
        "Beacon Credit Corp",
    ],
    "Infrastructure": [
        "National Grid Power Ltd",
        "Metro Transit Authority",
        "Coastal Ports & Logistics",
        "Solaris Renewable Infra",
        "Highway Tollways Trust",
    ],
    "Municipal": [
        "Metro Civic Water Board",
        "Urban Transit Municipal",
        "Regional Smart City Bond",
    ],
}


def _risk_free_rate_at_date(val_date: date, tenor_years: float, regime_shift: float = 0.0) -> float:
    """Simulated upward-sloping Nelson-Siegel-like risk-free yield curve."""
    base_short = 0.0615 + regime_shift
    slope = 0.0115 * (1.0 - np.exp(-max(tenor_years, 0.1) / 4.0))
    return float(max(0.01, base_short + slope))


def _safe_price_pct(
    face_value: float,
    coupon_rate: float,
    coupon_freq: str,
    day_count: str,
    issue_date: date,
    maturity_date: date,
    val_date: date,
    ytm: float,
) -> float:
    res = price_bond(
        BondPricingInput(
            face_value=face_value,
            coupon_rate=coupon_rate,
            coupon_frequency=coupon_freq,
            day_count=day_count,
            issue_date=issue_date,
            maturity_date=maturity_date,
            valuation_date=val_date,
            yield_to_maturity=ytm,
        )
    )
    return float(res.price_pct_of_face)


def generate_synthetic_datasets(
    n_bonds: int = 160,
    seed: int = 42,
    as_of_date: date = DEFAULT_AS_OF_DATE,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate both the current bond catalog (>=100 bonds) and multi-date ML panel.

    Returns:
        catalog_df: One row per bond as of `as_of_date`, ready for DB seeding & CSV export.
        panel_df: Multi-date panel across historical valuation dates for time-aware &
            instrument-aware training, conformal calibration, and out-of-sample testing.
    """
    rng = np.random.default_rng(seed)
    ratings = list(RATING_SPREAD_BPS.keys())
    rating_probs = np.array(
        [0.08, 0.07, 0.12, 0.09, 0.10, 0.12, 0.09, 0.09, 0.09, 0.06, 0.04, 0.03, 0.02]
    )
    rating_probs /= rating_probs.sum()

    bond_types = ["Corporate", "Financial", "Infrastructure", "Government", "Municipal"]
    type_probs = [0.44, 0.20, 0.16, 0.12, 0.08]
    freqs = [CouponFrequency.ANNUAL.name.title(), CouponFrequency.SEMIANNUAL.name.title(), CouponFrequency.QUARTERLY.name.title(), CouponFrequency.ZERO.name.title()]
    day_counts = [DayCountConvention.ACT_ACT.value, DayCountConvention.THIRTY_360.value, DayCountConvention.ACT_365.value]

    # Build 160 distinct synthetic bonds, making BOND-001 match the benchmark illustrative structure
    bond_specs: list[dict] = []
    for idx in range(1, n_bonds + 1):
        bond_id = f"BOND-{idx:03d}"
        if idx == 1:
            btype = "Corporate"
            issuer = "Apex Manufacturing Ltd"
            face_val = 10000.0
            coupon_rate = 0.08
            freq = "Semiannual"
            dc = "30/360"
            rating = "AA"
            currency = "INR"
            issue_dt = as_of_date - timedelta(days=365 * 3)
            mat_dt = as_of_date + timedelta(days=365 * 5)
            liq_label = "Low"
            liq_score = 0.32
            days_since_trade = 180
            n_trades = 2
            issuer_bias_bps = 14.0
        else:
            btype = str(rng.choice(bond_types, p=type_probs))
            issuer = str(rng.choice(ISSUER_POOLS[btype]))
            face_val = float(rng.choice([1000.0, 10000.0, 100000.0], p=[0.35, 0.50, 0.15]))
            rating = "AAA" if btype == "Government" and rng.random() < 0.7 else str(rng.choice(ratings, p=rating_probs))
            currency = str(rng.choice(["INR", "USD"], p=[0.70, 0.30]))
            freq = str(rng.choice(freqs, p=[0.22, 0.56, 0.14, 0.08]))
            dc = str(rng.choice(day_counts, p=[0.40, 0.35, 0.25]))

            age_years = float(rng.uniform(0.5, 6.0))
            rem_years = float(rng.uniform(0.75, 14.0))
            issue_dt = as_of_date - timedelta(days=int(round(age_years * 365.25)))
            mat_dt = as_of_date + timedelta(days=int(round(rem_years * 365.25)))

            if freq == "Zero":
                coupon_rate = 0.0
            else:
                base_c = 0.055 + (RATING_SPREAD_BPS[rating] / 10000.0) * 0.65 + rng.normal(0.0, 0.009)
                coupon_rate = float(np.round(np.clip(base_c, 0.03, 0.135), 4))

            liq_idx = int(rng.choice([0, 1, 2, 3], p=[0.20, 0.28, 0.32, 0.20]))
            liq_label, score_rng, days_rng, trades_rng = LIQUIDITY_LEVELS[liq_idx]
            liq_score = float(np.round(rng.uniform(*score_rng), 3))
            days_since_trade = int(rng.integers(days_rng[0], days_rng[1] + 1))
            n_trades = int(rng.integers(trades_rng[0], trades_rng[1] + 1))
            issuer_bias_bps = float(rng.normal(0.0, 22.0))

        bond_specs.append(
            {
                "bond_id": bond_id,
                "issuer_name": issuer,
                "bond_type": btype,
                "face_value": face_val,
                "coupon_rate": coupon_rate,
                "coupon_frequency": freq,
                "day_count": dc,
                "issue_date": issue_dt,
                "maturity_date": mat_dt,
                "credit_rating": rating,
                "currency": currency,
                "liquidity_indicator": liq_label,
                "liquidity_score": liq_score,
                "base_days_since_trade": days_since_trade,
                "num_historical_trades": n_trades,
                "issuer_bias_bps": issuer_bias_bps,
            }
        )

    # Historical valuation dates for panel generation (8 quarterly dates up to as_of_date)
    # Regime shifts create realistic time-varying rate dynamics so stale trades lag market moves.
    panel_dates = [
        (as_of_date - timedelta(days=90 * k), float(-0.006 + 0.0012 * (7 - k) + rng.normal(0, 0.0015)))
        for k in range(7, -1, -1)
    ]

    panel_rows: list[dict] = []
    catalog_rows: list[dict] = []

    for spec in bond_specs:
        for date_idx, (val_date, regime_shift) in enumerate(panel_dates):
            # Only include observations where bond was already issued and not yet matured
            if val_date <= spec["issue_date"] + timedelta(days=30) or val_date >= spec["maturity_date"] - timedelta(days=30):
                continue

            rem_mat = (spec["maturity_date"] - val_date).days / 365.25
            rf_rate = _risk_free_rate_at_date(val_date, rem_mat, regime_shift=regime_shift)
            base_spread_bps = RATING_SPREAD_BPS[spec["credit_rating"]] * BOND_TYPE_SPREAD_MULT[spec["bond_type"]]
            # Illiquidity premium: illiquid bonds require extra yield compensation
            illiq_prem_bps = (1.0 - spec["liquidity_score"]) * 75.0
            # True unobserved latent yield at val_date
            time_shock_bps = float(rng.normal(0.0, 14.0))
            true_spread = (base_spread_bps + illiq_prem_bps + spec["issuer_bias_bps"] + time_shock_bps) / 10000.0
            true_yield = max(0.005, rf_rate + true_spread)

            # Exact theoretical DCF price at true_yield
            dcf_true_pct = _safe_price_pct(
                face_value=100.0,
                coupon_rate=spec["coupon_rate"],
                coupon_freq=spec["coupon_frequency"],
                day_count=spec["day_count"],
                issue_date=spec["issue_date"],
                maturity_date=spec["maturity_date"],
                val_date=val_date,
                ytm=true_yield,
            )

            # Controlled heteroscedastic market microstructure noise:
            # Illiquid & longer-duration bonds have wider true price dispersion
            noise_scale = (0.12 + 1.45 * ((1.0 - spec["liquidity_score"]) ** 1.4)) * min(max(rem_mat / 5.0, 0.35), 1.9)
            true_fair_price_pct = float(np.clip(dcf_true_pct + rng.normal(0.0, noise_scale), 35.0, 165.0))

            # Simulate stale last trade (earlier regime!)
            is_final_snapshot = date_idx == len(panel_dates) - 1
            days_ago = spec["base_days_since_trade"] if is_final_snapshot else int(
                max(1, spec["base_days_since_trade"] + rng.integers(-15, 20))
            )
            last_trade_dt = max(spec["issue_date"], val_date - timedelta(days=days_ago))
            actual_days_since = (val_date - last_trade_dt).days

            # Missing last trade for ~15% of ultra-illiquid observations (never missing for BOND-001)
            has_last_trade = True if spec["bond_id"] == "BOND-001" else not (
                spec["liquidity_indicator"] == "Illiquid" and rng.random() < 0.25
            )
            if has_last_trade and last_trade_dt < spec["maturity_date"]:
                # Past rate environment had slightly different regime_shift & stale noise
                past_shift = regime_shift - float(rng.normal(0.0025, 0.0045)) * min(actual_days_since / 180.0, 1.5)
                past_rem = (spec["maturity_date"] - last_trade_dt).days / 365.25
                past_rf = _risk_free_rate_at_date(last_trade_dt, past_rem, regime_shift=past_shift)
                past_yield = max(0.005, past_rf + true_spread + float(rng.normal(0.0, 0.0025)))
                last_trade_pct = _safe_price_pct(
                    face_value=100.0,
                    coupon_rate=spec["coupon_rate"],
                    coupon_freq=spec["coupon_frequency"],
                    day_count=spec["day_count"],
                    issue_date=spec["issue_date"],
                    maturity_date=spec["maturity_date"],
                    val_date=last_trade_dt,
                    ytm=past_yield,
                )
                last_trade_pct = float(np.round(last_trade_pct + rng.normal(0.0, 0.35), 4))
                last_traded_price = float(np.round(last_trade_pct * spec["face_value"] / 100.0, 2))
                if spec["bond_id"] == "BOND-001" and is_final_snapshot:
                    last_traded_price = 9700.0
                    last_trade_pct = 97.0
            else:
                last_trade_dt = None
                last_trade_pct = np.nan
                last_traded_price = np.nan
                actual_days_since = 999

            # Observed YTM and credit spread are often missing for illiquid bonds!
            ytm_missing_prob = 0.08 if spec["liquidity_indicator"] == "High" else (0.30 if spec["liquidity_indicator"] == "Medium" else 0.65)
            obs_ytm = np.nan if (spec["bond_id"] == "BOND-001" and is_final_snapshot) or (rng.random() < ytm_missing_prob) else float(
                np.round(true_yield + rng.normal(0.0, 0.0018 * (1.2 - spec["liquidity_score"])), 5)
            )

            spread_missing_prob = 0.10 if spec["liquidity_indicator"] == "High" else 0.45
            obs_spread = np.nan if (rng.random() < spread_missing_prob) else float(
                np.round((base_spread_bps + float(rng.normal(0.0, 18.0))) / 10000.0, 5)
            )

            # Generate synthetic historical trade list for final catalog snapshot
            hist_trades: list[dict] = []
            if is_final_snapshot and has_last_trade and spec["num_historical_trades"] > 0:
                for t_i in range(spec["num_historical_trades"]):
                    t_days = actual_days_since + t_i * int(rng.integers(14, 48))
                    t_dt = val_date - timedelta(days=t_days)
                    if t_dt <= spec["issue_date"]:
                        continue
                    t_price_pct = float(
                        np.clip(
                            (last_trade_pct if not np.isnan(last_trade_pct) else dcf_true_pct)
                            + rng.normal(0.0, 0.55),
                            40.0,
                            160.0,
                        )
                    )
                    hist_trades.append(
                        {
                            "trade_date": t_dt.isoformat(),
                            "trade_price": round(t_price_pct * spec["face_value"] / 100.0, 2),
                            "trade_yield": round(float(true_yield + rng.normal(0.0, 0.003)), 5),
                            "volume": round(float(rng.uniform(5.0, 250.0) * spec["face_value"]), 2),
                        }
                    )

            hist_prices = [t["trade_price"] / spec["face_value"] * 100.0 for t in hist_trades]
            hist_vol = float(np.std(hist_prices)) if len(hist_prices) >= 2 else float(
                0.35 + (1.0 - spec["liquidity_score"]) * 0.9
            )

            row = {
                "bond_id": spec["bond_id"],
                "issuer_name": spec["issuer_name"],
                "bond_type": spec["bond_type"],
                "face_value": spec["face_value"],
                "coupon_rate": spec["coupon_rate"],
                "coupon_frequency": spec["coupon_frequency"],
                "day_count": spec["day_count"],
                "issue_date": spec["issue_date"].isoformat(),
                "maturity_date": spec["maturity_date"].isoformat(),
                "valuation_date": val_date.isoformat(),
                "remaining_maturity_years": round(rem_mat, 4),
                "credit_rating": spec["credit_rating"],
                "rating_ordinal": RATING_ORDINAL[spec["credit_rating"]],
                "currency": spec["currency"],
                "last_traded_price": None if np.isnan(last_traded_price) else last_traded_price,
                "last_traded_price_pct": None if np.isnan(last_trade_pct) else last_trade_pct,
                "last_traded_date": last_trade_dt.isoformat() if last_trade_dt else None,
                "days_since_last_trade": actual_days_since,
                "yield_to_maturity": None if np.isnan(obs_ytm) else obs_ytm,
                "market_reference_rate": round(rf_rate, 5),
                "credit_spread": None if np.isnan(obs_spread) else obs_spread,
                "liquidity_indicator": spec["liquidity_indicator"],
                "liquidity_score": spec["liquidity_score"],
                "num_historical_trades": spec["num_historical_trades"],
                "historical_price_volatility": round(hist_vol, 4),
                "true_fair_price_pct": round(true_fair_price_pct, 4),
                "true_fair_value": round(true_fair_price_pct * spec["face_value"] / 100.0, 2),
                "is_synthetic": True,
                "data_source": "synthetic_simulated",
            }
            panel_rows.append(row)

            if is_final_snapshot:
                cat_row = dict(row)
                cat_row["historical_transactions_json"] = json.dumps(hist_trades)
                catalog_rows.append(cat_row)

    catalog_df = pd.DataFrame(catalog_rows)
    panel_df = pd.DataFrame(panel_rows)
    return catalog_df, panel_df


def save_synthetic_datasets(
    catalog_path: Path,
    panel_path: Path | None = None,
    n_bonds: int = 160,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate and persist synthetic catalog and panel CSVs."""
    catalog_df, panel_df = generate_synthetic_datasets(n_bonds=n_bonds, seed=seed)
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_df.to_csv(catalog_path, index=False)
    if panel_path is not None:
        panel_path.parent.mkdir(parents=True, exist_ok=True)
        panel_df.to_csv(panel_path, index=False)
    return catalog_df, panel_df
