"""Split Conformal Prediction engine with locally-weighted difficulty scaling.

Implements finite-sample distribution-free prediction intervals under exchangeability:
Given calibration nonconformity scores s_i = |y_i - y_hat_i| / sigma_hat(x_i),
the calibrated finite-sample quantile at coverage level (1 - alpha) is the
k-th order statistic where k = ceil((n_cal + 1) * (1 - alpha)).

Statistically: a 95% prediction interval means that under exchangeability with the
calibration set, at least 95% of future realizations are expected to fall within their
respective intervals. It is NOT a 95% probability that a single point estimate is exact.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ConformalIntervalResult:
    """Calibrated conformal prediction intervals for a single or batch prediction."""

    lower_90: np.ndarray
    upper_90: np.ndarray
    lower_95: np.ndarray
    upper_95: np.ndarray
    width_90: np.ndarray
    width_95: np.ndarray
    local_scale: np.ndarray
    calibration_status: str
    warnings: tuple[str, ...]


class SplitConformalCalibrator:
    """Normalized Split Conformal Predictor for 90% and 95% prediction intervals."""

    def __init__(self, min_scale: float = 0.25, min_cal_samples: int = 30) -> None:
        self.min_scale = float(min_scale)
        self.min_cal_samples = int(min_cal_samples)
        self.n_cal_: int = 0
        self.cal_scores_: np.ndarray = np.array([], dtype=float)
        self.q_90_: float = 0.0
        self.q_95_: float = 0.0
        self.raw_q_90_: float = 0.0
        self.raw_q_95_: float = 0.0
        self.is_reliable_90_: bool = False
        self.is_reliable_95_: bool = False

    @staticmethod
    def finite_sample_quantile(scores: np.ndarray, alpha: float) -> tuple[float, bool]:
        """Compute exact finite-sample split-conformal quantile at level 1 - alpha.

        Returns (quantile_value, has_sufficient_samples).
        """
        n = len(scores)
        if n == 0:
            raise ValueError("Cannot compute conformal quantile on empty calibration scores.")
        sorted_scores = np.sort(np.asarray(scores, dtype=float))
        rank = math.ceil((n + 1) * (1.0 - alpha))
        if rank > n:
            # Finite-sample guarantee ceil((n+1)*(1-alpha)) <= n is violated when n is too small
            return float(sorted_scores[-1]), False
        idx = max(0, rank - 1)
        return float(sorted_scores[idx]), True

    def fit(
        self,
        y_cal: np.ndarray,
        y_pred_cal: np.ndarray,
        local_scales_cal: np.ndarray | None = None,
    ) -> "SplitConformalCalibrator":
        """Calibrate nonconformity quantiles on a held-out calibration dataset."""
        y_cal_arr = np.asarray(y_cal, dtype=float)
        y_pred_arr = np.asarray(y_pred_cal, dtype=float)
        if len(y_cal_arr) != len(y_pred_arr):
            raise ValueError("y_cal and y_pred_cal must have identical lengths.")
        if len(y_cal_arr) == 0:
            raise ValueError("Calibration set cannot be empty.")

        self.n_cal_ = len(y_cal_arr)
        abs_residuals = np.abs(y_cal_arr - y_pred_arr)

        if local_scales_cal is None:
            scales = np.ones_like(abs_residuals)
        else:
            scales = np.maximum(np.asarray(local_scales_cal, dtype=float), self.min_scale)

        self.cal_scores_ = abs_residuals / scales
        self.q_90_, suff_90 = self.finite_sample_quantile(self.cal_scores_, alpha=0.10)
        self.q_95_, suff_95 = self.finite_sample_quantile(self.cal_scores_, alpha=0.05)

        # Also track unnormalized (constant-width) conformal quantiles for diagnostics
        self.raw_q_90_, _ = self.finite_sample_quantile(abs_residuals, alpha=0.10)
        self.raw_q_95_, _ = self.finite_sample_quantile(abs_residuals, alpha=0.05)

        # Ensure monotonicity q_95 >= q_90
        self.q_95_ = max(self.q_95_, self.q_90_)
        self.is_reliable_90_ = bool(suff_90 and self.n_cal_ >= self.min_cal_samples)
        self.is_reliable_95_ = bool(suff_95 and self.n_cal_ >= self.min_cal_samples)
        return self

    def predict_intervals(
        self,
        y_pred: np.ndarray,
        local_scales: np.ndarray | None = None,
        lower_clip: float = 0.0,
    ) -> ConformalIntervalResult:
        """Produce calibrated 90% and 95% prediction intervals around point predictions."""
        if self.n_cal_ == 0:
            raise RuntimeError("SplitConformalCalibrator must be fitted before calling predict_intervals.")

        preds = np.asarray(y_pred, dtype=float)
        if local_scales is None:
            scales = np.ones_like(preds)
        else:
            scales = np.maximum(np.asarray(local_scales, dtype=float), self.min_scale)

        half_90 = self.q_90_ * scales
        half_95 = self.q_95_ * scales

        low_90 = np.maximum(preds - half_90, lower_clip)
        high_90 = np.maximum(preds + half_90, low_90)
        low_95 = np.minimum(low_90, np.maximum(preds - half_95, lower_clip))
        high_95 = np.maximum(high_90, preds + half_95)

        warnings: list[str] = []
        if not self.is_reliable_95_:
            status = "UNRELIABLE_INSUFFICIENT_CALIBRATION"
            warnings.append(
                f"Calibration sample count (n={self.n_cal_}) is too small for finite-sample 95% coverage "
                f"(requires >= {max(self.min_cal_samples, 19)} calibration observations)."
            )
        else:
            status = "CALIBRATED"

        return ConformalIntervalResult(
            lower_90=low_90,
            upper_90=high_90,
            lower_95=low_95,
            upper_95=high_95,
            width_90=high_90 - low_90,
            width_95=high_95 - low_95,
            local_scale=scales,
            calibration_status=status,
            warnings=tuple(warnings),
        )

    def evaluate_coverage(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        local_scales: np.ndarray | None = None,
    ) -> dict[str, float]:
        """Evaluate empirical coverage and mean interval width on held-out observations."""
        y_arr = np.asarray(y_true, dtype=float)
        res = self.predict_intervals(y_pred, local_scales=local_scales)
        cov_90 = float(np.mean((y_arr >= res.lower_90) & (y_arr <= res.upper_90)))
        cov_95 = float(np.mean((y_arr >= res.lower_95) & (y_arr <= res.upper_95)))
        return {
            "empirical_coverage_90": cov_90,
            "empirical_coverage_95": cov_95,
            "mean_width_90": float(np.mean(res.width_90)),
            "mean_width_95": float(np.mean(res.width_95)),
            "median_width_95": float(np.median(res.width_95)),
            "n_evaluated": float(len(y_arr)),
        }
