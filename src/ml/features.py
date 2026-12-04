"""Feature engineering and scikit-learn preprocessing pipeline without target leakage."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data_gen.synthetic_generator import RATING_ORDINAL, RATING_SPREAD_BPS
from src.pricing import BondPricingInput, CouponFrequency, DayCountConvention, price_bond

NUMERIC_FEATURES: list[str] = [
    "coupon_rate",
    "remaining_maturity_years",
    "log_face_value",
    "coupon_frequency_num",
    "rating_ordinal",
    "is_unknown_rating",
    "market_reference_rate",
    "credit_spread_filled",
    "has_credit_spread",
    "yield_to_maturity_filled",
    "has_ytm",
    "last_traded_price_pct_filled",
    "has_last_trade",
    "days_since_last_trade_capped",
    "log_days_since_trade",
    "liquidity_score",
    "num_historical_trades",
    "historical_price_volatility",
    "coupon_minus_rf",
    "coupon_vs_est_yield",
    "par_duration_approx",
    "coupon_duration_proxy",
    "dcf_proxy_pct",
    "last_trade_minus_proxy",
    "staleness_x_duration",
    "comparable_peer_price_pct",
    "comparable_peer_count",
]

CATEGORICAL_FEATURES: list[str] = [
    "bond_type",
    "day_count",
    "liquidity_indicator",
]

FEATURE_DISPLAY_NAMES: dict[str, str] = {
    "coupon_rate": "Coupon Rate",
    "remaining_maturity_years": "Remaining Maturity (Years)",
    "log_face_value": "Log Face Value",
    "coupon_frequency_num": "Coupon Frequency",
    "rating_ordinal": "Credit Rating (Ordinal)",
    "is_unknown_rating": "Unknown Credit Rating Flag",
    "market_reference_rate": "Market Reference Rate",
    "credit_spread_filled": "Credit Spread",
    "has_credit_spread": "Observed Credit Spread Available",
    "yield_to_maturity_filled": "Observed Yield to Maturity",
    "has_ytm": "Observed YTM Available",
    "last_traded_price_pct_filled": "Last Traded Price (% of Face)",
    "has_last_trade": "Last Trade Available",
    "days_since_last_trade_capped": "Days Since Last Trade",
    "log_days_since_trade": "Log Trade Staleness",
    "liquidity_score": "Liquidity Score",
    "num_historical_trades": "Historical Trade Count",
    "historical_price_volatility": "Historical Price Volatility",
    "coupon_minus_rf": "Coupon minus Risk-Free Rate",
    "coupon_vs_est_yield": "Coupon minus Estimated Yield",
    "par_duration_approx": "Approximate Duration",
    "coupon_duration_proxy": "Coupon-Duration Price Proxy",
    "dcf_proxy_pct": "Observable DCF Anchor Price (%)",
    "last_trade_minus_proxy": "Last Trade vs DCF Anchor Gap",
    "staleness_x_duration": "Staleness × Duration × Illiquidity",
    "comparable_peer_price_pct": "Comparable Peer Avg Price (%)",
    "comparable_peer_count": "Comparable Peer Count",
}


def _parse_date(val: Any) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _liquidity_score_from_label(label: str | None) -> float:
    mapping = {"High": 0.85, "Medium": 0.60, "Low": 0.35, "Illiquid": 0.12}
    return mapping.get(str(label or "Low").strip().title(), 0.35)


class BondFeatureEngineer(BaseEstimator, TransformerMixin):
    """Fits peer-group statistics strictly on training data to prevent target leakage."""

    def __init__(self) -> None:
        self.default_rf_rate_: float = 0.068
        self.default_spread_: float = 0.015
        self.default_price_pct_: float = 100.0
        self.default_vol_: float = 0.65
        self.rating_spread_priors_: dict[str, float] = {}
        self.peer_price_table_: dict[tuple[str, str], tuple[float, int]] = {}
        self.rating_price_table_: dict[str, tuple[float, int]] = {}

    @staticmethod
    def _maturity_bucket(rem_years: float) -> str:
        if rem_years <= 2.0:
            return "short"
        if rem_years <= 5.0:
            return "medium"
        if rem_years <= 10.0:
            return "long"
        return "ultra_long"

    def fit(self, X: pd.DataFrame, y: np.ndarray | pd.Series | None = None) -> "BondFeatureEngineer":
        df = X.copy()
        if "market_reference_rate" in df.columns and df["market_reference_rate"].notna().any():
            self.default_rf_rate_ = float(df["market_reference_rate"].median())
        if "credit_spread" in df.columns and df["credit_spread"].notna().any():
            self.default_spread_ = float(df["credit_spread"].median())
        if "historical_price_volatility" in df.columns and df["historical_price_volatility"].notna().any():
            self.default_vol_ = float(df["historical_price_volatility"].median())

        # Build rating spread priors from observed training spreads + domain table fallback
        self.rating_spread_priors_ = {
            r: bps / 10000.0 for r, bps in RATING_SPREAD_BPS.items()
        }
        if "credit_spread" in df.columns and "credit_rating" in df.columns:
            obs = df.dropna(subset=["credit_spread", "credit_rating"])
            for rating, grp in obs.groupby("credit_rating"):
                if len(grp) >= 3:
                    self.rating_spread_priors_[str(rating)] = float(grp["credit_spread"].median())

        # Peer price lookup using strictly training targets y (never val/cal/test)
        self.peer_price_table_ = {}
        self.rating_price_table_ = {}
        if y is not None:
            y_arr = np.asarray(y, dtype=float)
            self.default_price_pct_ = float(np.nanmedian(y_arr))
            temp = pd.DataFrame(
                {
                    "credit_rating": df["credit_rating"].fillna("NR").astype(str).values,
                    "mat_bucket": [
                        self._maturity_bucket(float(m))
                        for m in df["remaining_maturity_years"].fillna(5.0).values
                    ],
                    "target": y_arr,
                }
            )
            for (rating, bucket), grp in temp.groupby(["credit_rating", "mat_bucket"]):
                self.peer_price_table_[(str(rating), str(bucket))] = (
                    float(grp["target"].mean()),
                    int(len(grp)),
                )
            for rating, grp in temp.groupby("credit_rating"):
                self.rating_price_table_[str(rating)] = (
                    float(grp["target"].mean()),
                    int(len(grp)),
                )
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        rows: list[dict[str, Any]] = []
        for _, rec in X.iterrows():
            face_val = float(rec.get("face_value", 10000.0) or 10000.0)
            coupon_rate = float(rec.get("coupon_rate", 0.0) or 0.0)
            freq_raw = rec.get("coupon_frequency", "Semiannual")
            try:
                freq_num = CouponFrequency.parse(freq_raw).value
            except ValueError:
                freq_num = 2

            dc_raw = rec.get("day_count", "Actual/Actual")
            try:
                dc_str = DayCountConvention.parse(dc_raw).value
            except ValueError:
                dc_str = DayCountConvention.ACT_ACT.value

            val_date = _parse_date(rec.get("valuation_date", date.today()))
            issue_date = _parse_date(rec.get("issue_date", date(val_date.year - 2, val_date.month, min(val_date.day, 28))))
            maturity_date = _parse_date(rec.get("maturity_date", date(val_date.year + 5, val_date.month, min(val_date.day, 28))))

            rem_mat = rec.get("remaining_maturity_years")
            if rem_mat is None or pd.isna(rem_mat):
                rem_mat = max((maturity_date - val_date).days / 365.25, 0.01)
            else:
                rem_mat = max(float(rem_mat), 0.01)

            rating = str(rec.get("credit_rating") or "NR").strip().upper()
            is_unknown_rating = 1.0 if rating not in RATING_ORDINAL else 0.0
            rating_ord = float(RATING_ORDINAL.get(rating, 9))

            rf_raw = rec.get("market_reference_rate")
            rf_rate = self.default_rf_rate_ if rf_raw is None or pd.isna(rf_raw) else float(rf_raw)

            spread_raw = rec.get("credit_spread")
            has_spread = 0.0 if spread_raw is None or pd.isna(spread_raw) else 1.0
            spread_filled = (
                self.rating_spread_priors_.get(rating, self.default_spread_)
                if has_spread == 0.0
                else float(spread_raw)
            )

            ytm_raw = rec.get("yield_to_maturity")
            has_ytm = 0.0 if ytm_raw is None or pd.isna(ytm_raw) else 1.0
            est_yield = float(ytm_raw) if has_ytm == 1.0 else (rf_rate + spread_filled)

            last_pct_raw = rec.get("last_traded_price_pct")
            if (last_pct_raw is None or pd.isna(last_pct_raw)) and rec.get("last_traded_price") is not None and not pd.isna(rec.get("last_traded_price")):
                last_pct_raw = float(rec["last_traded_price"]) / face_val * 100.0
            has_last_trade = 0.0 if last_pct_raw is None or pd.isna(last_pct_raw) else 1.0

            days_raw = rec.get("days_since_last_trade")
            if days_raw is None or pd.isna(days_raw):
                ltd = rec.get("last_traded_date")
                if ltd is not None and not pd.isna(ltd):
                    days_since = max(0, (val_date - _parse_date(ltd)).days)
                else:
                    days_since = 365 if has_last_trade == 0.0 else 90
            else:
                days_since = max(0, int(days_raw))
            days_capped = float(min(days_since, 730))

            liq_ind = str(rec.get("liquidity_indicator") or "Low").strip().title()
            if liq_ind not in {"High", "Medium", "Low", "Illiquid"}:
                liq_ind = "Low"
            liq_score_raw = rec.get("liquidity_score")
            liq_score = (
                _liquidity_score_from_label(liq_ind)
                if liq_score_raw is None or pd.isna(liq_score_raw)
                else float(np.clip(float(liq_score_raw), 0.01, 1.0))
            )

            n_trades_raw = rec.get("num_historical_trades")
            n_trades = 0.0 if n_trades_raw is None or pd.isna(n_trades_raw) else float(max(0, int(n_trades_raw)))

            vol_raw = rec.get("historical_price_volatility")
            hist_vol = self.default_vol_ if vol_raw is None or pd.isna(vol_raw) else float(max(0.0, float(vol_raw)))

            # Observable DCF anchor price (strictly using observable inputs, never true latent yield)
            try:
                if val_date < maturity_date and issue_date < maturity_date:
                    dcf_res = price_bond(
                        BondPricingInput(
                            face_value=100.0,
                            coupon_rate=0.0 if freq_num == 0 else coupon_rate,
                            coupon_frequency=freq_num,
                            day_count=dc_str,
                            issue_date=issue_date,
                            maturity_date=maturity_date,
                            valuation_date=val_date,
                            yield_to_maturity=max(est_yield, -0.10),
                        )
                    )
                    dcf_proxy_pct = float(dcf_res.price_pct_of_face)
                else:
                    dcf_proxy_pct = 0.0
            except Exception:
                dcf_proxy_pct = 100.0

            last_trade_filled = dcf_proxy_pct if has_last_trade == 0.0 else float(last_pct_raw)

            par_dur = rem_mat / max(1.0 + est_yield / 2.0, 0.25)
            coupon_dur_proxy = (coupon_rate - est_yield) * par_dur * 100.0

            bucket = self._maturity_bucket(rem_mat)
            if (rating, bucket) in self.peer_price_table_:
                peer_price, peer_count = self.peer_price_table_[(rating, bucket)]
            elif rating in self.rating_price_table_:
                peer_price, peer_count = self.rating_price_table_[rating]
            else:
                peer_price, peer_count = self.default_price_pct_, 0

            btype = str(rec.get("bond_type") or "Corporate").strip().title()
            if btype not in {"Corporate", "Government", "Financial", "Infrastructure", "Municipal"}:
                btype = "Corporate"

            rows.append(
                {
                    "coupon_rate": coupon_rate,
                    "remaining_maturity_years": rem_mat,
                    "log_face_value": float(np.log1p(face_val)),
                    "coupon_frequency_num": float(freq_num),
                    "rating_ordinal": rating_ord,
                    "is_unknown_rating": is_unknown_rating,
                    "market_reference_rate": rf_rate,
                    "credit_spread_filled": spread_filled,
                    "has_credit_spread": has_spread,
                    "yield_to_maturity_filled": est_yield,
                    "has_ytm": has_ytm,
                    "last_traded_price_pct_filled": last_trade_filled,
                    "has_last_trade": has_last_trade,
                    "days_since_last_trade_capped": days_capped,
                    "log_days_since_trade": float(np.log1p(days_capped)),
                    "liquidity_score": liq_score,
                    "num_historical_trades": n_trades,
                    "historical_price_volatility": hist_vol,
                    "coupon_minus_rf": coupon_rate - rf_rate,
                    "coupon_vs_est_yield": coupon_rate - est_yield,
                    "par_duration_approx": par_dur,
                    "coupon_duration_proxy": coupon_dur_proxy,
                    "dcf_proxy_pct": dcf_proxy_pct,
                    "last_trade_minus_proxy": (last_trade_filled - dcf_proxy_pct) if has_last_trade == 1.0 else 0.0,
                    "staleness_x_duration": float(np.log1p(days_capped) * par_dur * (1.0 - liq_score)),
                    "comparable_peer_price_pct": float(peer_price),
                    "comparable_peer_count": float(peer_count),
                    "bond_type": btype,
                    "day_count": dc_str,
                    "liquidity_indicator": liq_ind,
                }
            )
        return pd.DataFrame(rows)


def build_preprocessor() -> ColumnTransformer:
    """Create the scikit-learn ColumnTransformer for numerical & categorical features."""
    numeric_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, NUMERIC_FEATURES),
            ("cat", categorical_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )
