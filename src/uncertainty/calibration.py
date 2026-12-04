"""Calibration diagnostics, stratified coverage, and statistical messaging helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.uncertainty.conformal import SplitConformalCalibrator


def compute_calibration_diagnostics(
    calibrator: SplitConformalCalibrator,
    y_test: np.ndarray,
    y_pred_test: np.ndarray,
    local_scales_test: np.ndarray,
    test_meta_df: pd.DataFrame | None = None,
) -> dict:
    """Compute overall and liquidity-stratified calibration diagnostics on the held-out test set."""
    y_arr = np.asarray(y_test, dtype=float)
    pred_arr = np.asarray(y_pred_test, dtype=float)
    scales_arr = np.asarray(local_scales_test, dtype=float)

    intervals = calibrator.predict_intervals(pred_arr, local_scales=scales_arr)
    overall = calibrator.evaluate_coverage(y_arr, pred_arr, local_scales=scales_arr)

    # Also compute unnormalized constant-width conformal baseline for comparison
    raw_cov_90 = float(np.mean(np.abs(y_arr - pred_arr) <= calibrator.raw_q_90_))
    raw_cov_95 = float(np.mean(np.abs(y_arr - pred_arr) <= calibrator.raw_q_95_))

    stratified: list[dict] = []
    if test_meta_df is not None and "liquidity_indicator" in test_meta_df.columns:
        liq_series = test_meta_df["liquidity_indicator"].fillna("Low").astype(str).values
        for level in ["High", "Medium", "Low", "Illiquid"]:
            mask = liq_series == level
            if int(np.sum(mask)) == 0:
                continue
            cov90 = float(np.mean((y_arr[mask] >= intervals.lower_90[mask]) & (y_arr[mask] <= intervals.upper_90[mask])))
            cov95 = float(np.mean((y_arr[mask] >= intervals.lower_95[mask]) & (y_arr[mask] <= intervals.upper_95[mask])))
            stratified.append(
                {
                    "liquidity_tier": level,
                    "count": int(np.sum(mask)),
                    "coverage_90": round(cov90, 4),
                    "coverage_95": round(cov95, 4),
                    "mean_width_90": round(float(np.mean(intervals.width_90[mask])), 4),
                    "mean_width_95": round(float(np.mean(intervals.width_95[mask])), 4),
                }
            )

    # Calibration curve across nominal alpha grid
    curve_points: list[dict] = []
    for target_cov in [0.50, 0.70, 0.80, 0.90, 0.95]:
        alpha = 1.0 - target_cov
        q_lvl, suff = calibrator.finite_sample_quantile(calibrator.cal_scores_, alpha=alpha)
        half = q_lvl * np.maximum(scales_arr, calibrator.min_scale)
        emp = float(np.mean((y_arr >= pred_arr - half) & (y_arr <= pred_arr + half)))
        curve_points.append(
            {
                "nominal_coverage": target_cov,
                "empirical_coverage": round(emp, 4),
                "mean_width": round(float(np.mean(2.0 * half)), 4),
                "sufficient_samples": suff,
            }
        )

    return {
        "method": "Normalized Split Conformal Prediction",
        "calibration_samples": int(calibrator.n_cal_),
        "test_samples": int(len(y_arr)),
        "conformal_quantile_90": round(float(calibrator.q_90_), 4),
        "conformal_quantile_95": round(float(calibrator.q_95_), 4),
        "is_reliable_90": calibrator.is_reliable_90_,
        "is_reliable_95": calibrator.is_reliable_95_,
        "overall": {
            "empirical_coverage_90": round(overall["empirical_coverage_90"], 4),
            "empirical_coverage_95": round(overall["empirical_coverage_95"], 4),
            "mean_width_90": round(overall["mean_width_90"], 4),
            "mean_width_95": round(overall["mean_width_95"], 4),
            "median_width_95": round(overall["median_width_95"], 4),
        },
        "unnormalized_baseline": {
            "empirical_coverage_90": round(raw_cov_90, 4),
            "empirical_coverage_95": round(raw_cov_95, 4),
            "constant_width_90": round(2.0 * calibrator.raw_q_90_, 4),
            "constant_width_95": round(2.0 * calibrator.raw_q_95_, 4),
        },
        "stratified_by_liquidity": stratified,
        "calibration_curve": curve_points,
        "statistical_disclaimer": (
            "Prediction intervals are calibrated via finite-sample split conformal prediction on held-out "
            "synthetic data. A 95% prediction interval denotes expected marginal coverage across exchangeable "
            "observations—not a 95% probability that a single point estimate equals true market value, nor a "
            "confidence interval for a population mean."
        ),
    }
