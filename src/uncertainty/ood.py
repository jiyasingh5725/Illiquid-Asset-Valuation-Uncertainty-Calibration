"""Out-of-distribution (OOD) detection and data sufficiency assessment."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


OOD_MONITORED_FEATURES: list[str] = [
    "coupon_rate",
    "remaining_maturity_years",
    "rating_ordinal",
    "market_reference_rate",
    "credit_spread_filled",
    "liquidity_score",
    "days_since_last_trade_capped",
]


@dataclass(frozen=True)
class OODAssessment:
    """Out-of-distribution and data sufficiency evaluation for a bond."""

    ood_flag: bool
    ood_score: float
    ood_threshold: float
    ood_reasons: tuple[str, ...]
    data_sufficiency: str  # HIGH | MODERATE | LOW | INSUFFICIENT
    reliability_label: str  # HIGH | MODERATE | LOW | UNRELIABLE
    warnings: tuple[str, ...]


class OODDetector:
    """Multivariate Mahalanobis + univariate range OOD detector fitted on training data."""

    def __init__(self, percentile_threshold: float = 99.0) -> None:
        self.percentile_threshold = float(percentile_threshold)
        self.mean_: np.ndarray = np.array([])
        self.inv_cov_: np.ndarray = np.array([])
        self.threshold_: float = 10.0
        self.feature_bounds_: dict[str, tuple[float, float]] = {}

    def fit(self, engineered_df: pd.DataFrame) -> "OODDetector":
        mat = engineered_df[OOD_MONITORED_FEATURES].to_numpy(dtype=float)
        self.mean_ = np.mean(mat, axis=0)
        cov = np.cov(mat, rowvar=False)
        # Regularize covariance matrix for numerical stability
        reg = np.eye(cov.shape[0]) * 1e-4
        self.inv_cov_ = np.linalg.pinv(cov + reg)

        dists = self._mahalanobis_batch(mat)
        self.threshold_ = float(np.percentile(dists, self.percentile_threshold))

        self.feature_bounds_ = {}
        for col in OOD_MONITORED_FEATURES:
            col_vals = engineered_df[col].to_numpy(dtype=float)
            self.feature_bounds_[col] = (float(np.min(col_vals)), float(np.max(col_vals)))
        return self

    def _mahalanobis_batch(self, mat: np.ndarray) -> np.ndarray:
        diff = mat - self.mean_
        left = diff @ self.inv_cov_
        sq = np.maximum(np.sum(left * diff, axis=1), 0.0)
        return np.sqrt(sq)

    def assess(self, engineered_row: pd.Series) -> OODAssessment:
        """Assess OOD status and data sufficiency for a single engineered bond row."""
        vec = engineered_row[OOD_MONITORED_FEATURES].to_numpy(dtype=float).reshape(1, -1)
        dist = float(self._mahalanobis_batch(vec)[0])

        reasons: list[str] = []
        warnings: list[str] = []

        if dist > self.threshold_:
            reasons.append(
                f"Multivariate feature distance ({dist:.2f}) exceeds 99th training percentile ({self.threshold_:.2f})."
            )

        if float(engineered_row.get("is_unknown_rating", 0.0)) > 0.5:
            reasons.append("Credit rating is unknown or unrated (mapped to fallback BBB tier).")

        for col, (lo, hi) in self.feature_bounds_.items():
            val = float(engineered_row[col])
            span = max(hi - lo, 1e-6)
            if val < lo - 0.10 * span or val > hi + 0.10 * span:
                reasons.append(
                    f"Feature '{col}' ({val:.4g}) lies outside training range [{lo:.4g}, {hi:.4g}]."
                )

        has_ytm = float(engineered_row.get("has_ytm", 0.0)) > 0.5
        has_spread = float(engineered_row.get("has_credit_spread", 0.0)) > 0.5
        has_last_trade = float(engineered_row.get("has_last_trade", 0.0)) > 0.5
        days_stale = float(engineered_row.get("days_since_last_trade_capped", 365.0))
        liq_score = float(engineered_row.get("liquidity_score", 0.35))
        peer_count = int(engineered_row.get("comparable_peer_count", 0))
        n_trades = int(engineered_row.get("num_historical_trades", 0))

        # Score data availability
        avail_points = 0
        if has_ytm:
            avail_points += 2
        if has_spread:
            avail_points += 1
        if has_last_trade:
            avail_points += 2 if days_stale <= 90 else 1
        if n_trades >= 5:
            avail_points += 2
        elif n_trades >= 1:
            avail_points += 1
        if peer_count >= 10:
            avail_points += 1

        if peer_count < 3:
            warnings.append(
                f"Only {peer_count} comparable training observations found in rating/maturity bucket."
            )
        if not has_ytm and not has_spread and not has_last_trade:
            warnings.append(
                "No YTM, credit spread, or last traded price supplied; valuation relies purely on structural terms and market reference rate."
            )
        elif has_last_trade and days_stale > 120:
            warnings.append(
                f"Last observed trade is stale ({int(days_stale)} days old); market regime shifts widen fair-value uncertainty."
            )
        if liq_score < 0.25:
            warnings.append(
                f"Very low liquidity (liquidity_score={liq_score:.2f}); price discovery is sparse."
            )

        if avail_points >= 6 and liq_score >= 0.55:
            data_sufficiency = "HIGH"
        elif avail_points >= 4:
            data_sufficiency = "MODERATE"
        elif avail_points >= 2:
            data_sufficiency = "LOW"
        else:
            data_sufficiency = "INSUFFICIENT"

        ood_flag = len(reasons) > 0
        if ood_flag:
            warnings.append(
                "Out-of-distribution input detected: conformal exchangeability assumptions may be violated."
            )

        if ood_flag or data_sufficiency == "INSUFFICIENT":
            reliability = "UNRELIABLE" if (ood_flag and data_sufficiency == "INSUFFICIENT") else "LOW"
        elif data_sufficiency == "LOW":
            reliability = "MODERATE"
        else:
            reliability = "HIGH" if data_sufficiency == "HIGH" else "MODERATE"

        return OODAssessment(
            ood_flag=ood_flag,
            ood_score=dist,
            ood_threshold=self.threshold_,
            ood_reasons=tuple(reasons),
            data_sufficiency=data_sufficiency,
            reliability_label=reliability,
            warnings=tuple(warnings),
        )
