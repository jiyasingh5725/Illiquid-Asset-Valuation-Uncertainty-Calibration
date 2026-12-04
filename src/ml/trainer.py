"""ML model training, instrument/time-aware validation, conformal calibration, and artifact export."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

from src.ml.features import (
    CATEGORICAL_FEATURES,
    FEATURE_DISPLAY_NAMES,
    NUMERIC_FEATURES,
    BondFeatureEngineer,
    build_preprocessor,
)
from src.uncertainty.calibration import compute_calibration_diagnostics
from src.uncertainty.conformal import SplitConformalCalibrator
from src.uncertainty.ood import OODDetector
from src.uncertainty.quantile_reg import QuantileRegressionSuite


def _regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_t, y_p))
    rmse = float(math.sqrt(mean_squared_error(y_t, y_p)))
    r2 = float(r2_score(y_t, y_p))
    # Avoid division by zero in MAPE
    safe_mask = np.abs(y_t) > 1e-6
    mape = (
        float(mean_absolute_percentage_error(y_t[safe_mask], y_p[safe_mask]) * 100.0)
        if np.any(safe_mask)
        else 0.0
    )
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "mape_pct": round(mape, 4),
    }


def split_time_and_instrument_aware(
    panel_df: pd.DataFrame,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split panel observations with zero bond_id overlap across train, cal, and test,
    and withhold the latest valuation_date from training to avoid temporal leakage.
    """
    df = panel_df.copy()
    df["valuation_date_str"] = df["valuation_date"].astype(str)
    unique_dates = sorted(df["valuation_date_str"].unique())
    latest_date = unique_dates[-1] if len(unique_dates) > 1 else None

    unique_bonds = sorted(df["bond_id"].unique())
    rng = np.random.default_rng(seed)
    shuffled = list(unique_bonds)
    rng.shuffle(shuffled)

    n = len(shuffled)
    n_train = int(round(n * 0.60))
    n_cal = int(round(n * 0.20))

    train_bonds = set(shuffled[:n_train])
    cal_bonds = set(shuffled[n_train : n_train + n_cal])
    test_bonds = set(shuffled[n_train + n_cal :])

    train_mask = df["bond_id"].isin(train_bonds)
    if latest_date is not None:
        train_mask = train_mask & (df["valuation_date_str"] != latest_date)

    cal_mask = df["bond_id"].isin(cal_bonds)
    test_mask = df["bond_id"].isin(test_bonds)

    train_df = df.loc[train_mask].reset_index(drop=True)
    cal_df = df.loc[cal_mask].reset_index(drop=True)
    test_df = df.loc[test_mask].reset_index(drop=True)
    return train_df, cal_df, test_df


def _build_candidate_estimators(seed: int) -> dict[str, Any]:
    return {
        "Baseline (Training Median)": DummyRegressor(strategy="median"),
        "Linear Regression": Ridge(alpha=1.0),
        "Random Forest": RandomForestRegressor(
            n_estimators=220,
            max_depth=12,
            min_samples_leaf=3,
            random_state=seed,
            n_jobs=-1,
        ),
        "Gradient Boosting": GradientBoostingRegressor(
            n_estimators=220,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.85,
            min_samples_leaf=5,
            random_state=seed,
        ),
        "XGBoost": XGBRegressor(
            n_estimators=260,
            max_depth=4,
            learning_rate=0.045,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=1.5,
            random_state=seed,
            n_jobs=4,
            verbosity=0,
        ),
    }


def _extract_feature_names(preprocessor: Any) -> list[str]:
    names: list[str] = []
    for name, trans, cols in preprocessor.transformers_:
        if name == "num":
            names.extend(list(cols))
        elif name == "cat":
            ohe = trans.named_steps["onehot"]
            names.extend([str(c) for c in ohe.get_feature_names_out(cols)])
    return names


def _extract_feature_importances(
    model: Any,
    feature_names: list[str],
    X_sample: np.ndarray,
) -> list[dict[str, Any]]:
    raw_imp: np.ndarray | None = None
    if hasattr(model, "feature_importances_"):
        raw_imp = np.asarray(model.feature_importances_, dtype=float)
    elif hasattr(model, "coef_"):
        raw_imp = np.abs(np.asarray(model.coef_, dtype=float)).ravel()

    if raw_imp is None or len(raw_imp) != len(feature_names):
        return []

    total = float(np.sum(raw_imp)) or 1.0
    items = []
    for fname, val in zip(feature_names, raw_imp):
        items.append(
            {
                "feature": fname,
                "display_name": FEATURE_DISPLAY_NAMES.get(fname, fname.replace("_", " ").title()),
                "importance": round(float(val / total), 5),
            }
        )
    items.sort(key=lambda d: d["importance"], reverse=True)
    return items


def train_and_evaluate(
    panel_df: pd.DataFrame,
    catalog_df: pd.DataFrame,
    models_dir: Path,
    seed: int = 42,
    target_col: str = "true_fair_price_pct",
) -> dict[str, Any]:
    """Train candidate ML models, select best via GroupKFold CV, calibrate uncertainty,
    evaluate on strictly held-out test observations, and export artifacts.
    """
    models_dir.mkdir(parents=True, exist_ok=True)
    train_df, cal_df, test_df = split_time_and_instrument_aware(panel_df, seed=seed)

    y_train = train_df[target_col].to_numpy(dtype=float)
    y_cal = cal_df[target_col].to_numpy(dtype=float)
    y_test = test_df[target_col].to_numpy(dtype=float)

    # Fit feature engineer & preprocessor strictly on training data
    engineer = BondFeatureEngineer()
    X_train_eng = engineer.fit_transform(train_df, y_train)
    X_cal_eng = engineer.transform(cal_df)
    X_test_eng = engineer.transform(test_df)

    preprocessor = build_preprocessor()
    X_train_mat = preprocessor.fit_transform(X_train_eng)
    X_cal_mat = preprocessor.transform(X_cal_eng)
    X_test_mat = preprocessor.transform(X_test_eng)
    feature_names = _extract_feature_names(preprocessor)

    # Evaluate candidates using GroupKFold (by bond_id) on train set for leak-free model selection
    n_groups = min(5, train_df["bond_id"].nunique())
    gkf = GroupKFold(n_splits=max(2, n_groups))
    groups_train = train_df["bond_id"].values

    candidates = _build_candidate_estimators(seed)
    comparison_rows: list[dict[str, Any]] = []
    fitted_models: dict[str, Any] = {}

    for model_name, estimator in candidates.items():
        oof_preds = np.zeros_like(y_train)
        for tr_idx, va_idx in gkf.split(train_df, y_train, groups=groups_train):
            fold_eng = BondFeatureEngineer()
            fold_X_tr = fold_eng.fit_transform(train_df.iloc[tr_idx], y_train[tr_idx])
            fold_X_va = fold_eng.transform(train_df.iloc[va_idx])

            fold_prep = build_preprocessor()
            fold_mat_tr = fold_prep.fit_transform(fold_X_tr)
            fold_mat_va = fold_prep.transform(fold_X_va)

            fold_est = _build_candidate_estimators(seed)[model_name]
            fold_est.fit(fold_mat_tr, y_train[tr_idx])
            oof_preds[va_idx] = fold_est.predict(fold_mat_va)

        cv_metrics = _regression_metrics(y_train, oof_preds)

        # Fit final candidate on full train split and evaluate on held-out test split
        estimator.fit(X_train_mat, y_train)
        fitted_models[model_name] = estimator
        test_preds = estimator.predict(X_test_mat)
        test_metrics = _regression_metrics(y_test, test_preds)

        comparison_rows.append(
            {
                "model_name": model_name,
                "is_baseline": model_name.startswith("Baseline"),
                "cv_mae": cv_metrics["mae"],
                "cv_rmse": cv_metrics["rmse"],
                "cv_r2": cv_metrics["r2"],
                "cv_mape_pct": cv_metrics["mape_pct"],
                "test_mae": test_metrics["mae"],
                "test_rmse": test_metrics["rmse"],
                "test_r2": test_metrics["r2"],
                "test_mape_pct": test_metrics["mape_pct"],
            }
        )

    # Also record Deterministic Observable DCF Anchor baseline on test set
    dcf_anchor_test = X_test_eng["dcf_proxy_pct"].to_numpy(dtype=float)
    dcf_test_metrics = _regression_metrics(y_test, dcf_anchor_test)
    comparison_rows.append(
        {
            "model_name": "Observable DCF Anchor (No ML)",
            "is_baseline": True,
            "cv_mae": None,
            "cv_rmse": None,
            "cv_r2": None,
            "cv_mape_pct": None,
            "test_mae": dcf_test_metrics["mae"],
            "test_rmse": dcf_test_metrics["rmse"],
            "test_r2": dcf_test_metrics["r2"],
            "test_mape_pct": dcf_test_metrics["mape_pct"],
        }
    )

    # Select best non-baseline model by lowest CV RMSE (without peeking at test)
    ml_candidates = [r for r in comparison_rows if not r["is_baseline"]]
    best_row = min(ml_candidates, key=lambda r: float(r["cv_rmse"]))
    best_model_name = best_row["model_name"]
    best_model = fitted_models[best_model_name]
    for r in comparison_rows:
        r["is_selected"] = r["model_name"] == best_model_name

    # Train Quantile Regression Suite strictly on train split
    quantile_suite = QuantileRegressionSuite(random_state=seed)
    quantile_suite.fit(X_train_mat, y_train)
    qr_cal_preds = quantile_suite.predict(X_cal_mat)
    qr_test_preds = quantile_suite.predict(X_test_mat)
    qr_eval = quantile_suite.evaluate(X_test_mat, y_test)

    # Local difficulty scale sigma_hat(x) from training-fitted quantile spread (90% spread / 3.29)
    # Strictly independent of cal and test targets!
    local_scales_cal = np.maximum(qr_cal_preds.spread_90 / 3.29, 0.25)
    local_scales_test = np.maximum(qr_test_preds.spread_90 / 3.29, 0.25)

    # Calibrate Split Conformal intervals strictly on held-out calibration split
    y_pred_cal = best_model.predict(X_cal_mat)
    conformal = SplitConformalCalibrator(min_scale=0.25, min_cal_samples=30)
    conformal.fit(y_cal=y_cal, y_pred_cal=y_pred_cal, local_scales_cal=local_scales_cal)

    # Evaluate final model + calibrated intervals on strictly held-out test split
    y_pred_test = best_model.predict(X_test_mat)
    best_test_metrics = _regression_metrics(y_test, y_pred_test)
    calibration_diag = compute_calibration_diagnostics(
        calibrator=conformal,
        y_test=y_test,
        y_pred_test=y_pred_test,
        local_scales_test=local_scales_test,
        test_meta_df=test_df,
    )

    # Out-of-time subset on the latest valuation date within test_df
    latest_date_str = str(sorted(test_df["valuation_date"].astype(str).unique())[-1])
    oot_mask = test_df["valuation_date"].astype(str).values == latest_date_str
    oot_metrics = _regression_metrics(y_test[oot_mask], y_pred_test[oot_mask]) if np.any(oot_mask) else best_test_metrics

    # Fit OOD detector strictly on training engineered features
    ood_detector = OODDetector(percentile_threshold=99.0)
    ood_detector.fit(X_train_eng)

    # Global feature importance
    feature_importances = _extract_feature_importances(best_model, feature_names, X_train_mat)

    # Scatter & residual diagnostics from held-out test set for UI charts
    residuals_test = y_test - y_pred_test
    test_intervals = conformal.predict_intervals(y_pred_test, local_scales=local_scales_test)
    scatter_points = []
    for i in range(len(y_test)):
        scatter_points.append(
            {
                "bond_id": str(test_df.iloc[i]["bond_id"]),
                "liquidity": str(test_df.iloc[i]["liquidity_indicator"]),
                "rating": str(test_df.iloc[i]["credit_rating"]),
                "actual": round(float(y_test[i]), 3),
                "predicted": round(float(y_pred_test[i]), 3),
                "residual": round(float(residuals_test[i]), 3),
                "lower_95": round(float(test_intervals.lower_95[i]), 3),
                "upper_95": round(float(test_intervals.upper_95[i]), 3),
                "covered_95": bool(test_intervals.lower_95[i] <= y_test[i] <= test_intervals.upper_95[i]),
            }
        )

    counts, bin_edges = np.histogram(residuals_test, bins=14)
    residual_hist = [
        {
            "bin_label": f"{bin_edges[j]:.2f} to {bin_edges[j+1]:.2f}",
            "bin_mid": round(float((bin_edges[j] + bin_edges[j + 1]) / 2.0), 3),
            "count": int(counts[j]),
        }
        for j in range(len(counts))
    ]

    # Save catalog peer pool (structural info + observable market features) for comparable-bond lookup
    peer_pool = catalog_df[
        [
            "bond_id",
            "issuer_name",
            "bond_type",
            "face_value",
            "coupon_rate",
            "remaining_maturity_years",
            "credit_rating",
            "rating_ordinal",
            "liquidity_indicator",
            "liquidity_score",
            "last_traded_price_pct",
            "yield_to_maturity",
            "credit_spread",
            "is_synthetic",
        ]
    ].copy()

    bundle = {
        "version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "selected_model_name": best_model_name,
        "engineer": engineer,
        "preprocessor": preprocessor,
        "feature_names": feature_names,
        "model": best_model,
        "quantile_suite": quantile_suite,
        "conformal_calibrator": conformal,
        "ood_detector": ood_detector,
        "peer_pool": peer_pool,
        "background_sample_mat": X_train_mat[: min(120, len(X_train_mat))],
    }
    joblib.dump(bundle, models_dir / "bondiq_bundle.joblib")

    metrics_payload = {
        "trained_at": bundle["trained_at"],
        "selected_model": best_model_name,
        "dataset_summary": {
            "total_panel_rows": int(len(panel_df)),
            "train_rows": int(len(train_df)),
            "calibration_rows": int(len(cal_df)),
            "test_rows": int(len(test_df)),
            "train_bonds": int(train_df["bond_id"].nunique()),
            "calibration_bonds": int(cal_df["bond_id"].nunique()),
            "test_bonds": int(test_df["bond_id"].nunique()),
            "is_synthetic": True,
            "synthetic_disclaimer": (
                "Metrics below are measured on held-out synthetic panel observations. "
                "Performance on simulated data validates internal pipeline consistency and "
                "calibration mechanics, not live real-world trading accuracy."
            ),
        },
        "best_model_test_metrics": best_test_metrics,
        "out_of_time_metrics": {
            "valuation_date": latest_date_str,
            "n_rows": int(np.sum(oot_mask)),
            **oot_metrics,
        },
        "quantile_regression_metrics": {k: round(float(v), 4) for k, v in qr_eval.items()},
        "calibration_diagnostics": calibration_diag,
        "model_comparison": comparison_rows,
        "feature_importances": feature_importances[:15],
        "test_scatter": scatter_points,
        "residual_histogram": residual_hist,
    }
    (models_dir / "model_metrics.json").write_text(
        json.dumps(metrics_payload, indent=2),
        encoding="utf-8",
    )
    return metrics_payload
