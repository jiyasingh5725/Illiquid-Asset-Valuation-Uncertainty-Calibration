"""Explainable valuation engine: SHAP/attribution, comparable bonds, sensitivity analysis, and narrative."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.data_gen.synthetic_generator import RATING_ORDINAL
from src.ml.features import FEATURE_DISPLAY_NAMES
from src.ml.predictor import BondValuationPredictor, MLValuationOutput


def _human_feature_label(raw_name: str) -> str:
    if raw_name in FEATURE_DISPLAY_NAMES:
        return FEATURE_DISPLAY_NAMES[raw_name]
    if "_" in raw_name:
        return raw_name.replace("_", " ").title()
    return raw_name


def compute_local_attributions(
    bundle: dict[str, Any],
    X_vec: np.ndarray,
    top_k: int = 8,
) -> tuple[list[dict[str, Any]], str]:
    """Compute local feature attributions using SHAP when feasible, with perturbation fallback.

    Note: Attributions reflect model association/sensitivity, not causal proof.
    """
    model = bundle["model"]
    feature_names: list[str] = bundle["feature_names"]
    bg_mat: np.ndarray = bundle["background_sample_mat"]
    x_2d = X_vec.reshape(1, -1)

    shap_vals: np.ndarray | None = None
    method_used = "mean_baseline_perturbation"

    try:
        import shap  # type: ignore

        if hasattr(model, "coef_"):
            explainer = shap.LinearExplainer(model, bg_mat)
            sv = explainer.shap_values(x_2d)
            shap_vals = np.asarray(sv, dtype=float).ravel()
            method_used = "SHAP LinearExplainer"
        elif hasattr(model, "get_booster") or model.__class__.__name__ in {
            "RandomForestRegressor",
            "GradientBoostingRegressor",
            "XGBRegressor",
        }:
            explainer = shap.TreeExplainer(model)
            sv = explainer.shap_values(x_2d)
            shap_vals = np.asarray(sv, dtype=float).ravel()
            method_used = "SHAP TreeExplainer"
    except Exception:
        shap_vals = None

    if shap_vals is None or len(shap_vals) != len(feature_names):
        # Fast, deterministic single-feature baseline replacement attribution
        bg_mean = np.mean(bg_mat, axis=0)
        full_pred = float(model.predict(x_2d)[0])
        diffs = []
        for idx in range(len(feature_names)):
            x_alt = x_2d.copy()
            x_alt[0, idx] = bg_mean[idx]
            alt_pred = float(model.predict(x_alt)[0])
            diffs.append(full_pred - alt_pred)
        shap_vals = np.asarray(diffs, dtype=float)
        method_used = "Baseline Replacement Sensitivity"

    items = []
    for fname, val in zip(feature_names, shap_vals):
        items.append(
            {
                "feature": fname,
                "display_name": _human_feature_label(fname),
                "impact_pct_of_face": round(float(val), 4),
                "abs_impact": round(float(abs(val)), 4),
                "direction": "positive" if val >= 0 else "negative",
            }
        )
    items.sort(key=lambda d: d["abs_impact"], reverse=True)
    return items[:top_k], method_used


def find_comparable_bonds(
    bundle: dict[str, Any],
    bond_record: dict[str, Any],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Find the closest comparable bonds from the reference catalog pool."""
    pool: pd.DataFrame = bundle.get("peer_pool")
    if pool is None or pool.empty:
        return []

    target_id = str(bond_record.get("bond_id") or "")
    target_rating = str(bond_record.get("credit_rating") or "BBB").upper()
    target_ord = RATING_ORDINAL.get(target_rating, 9)
    target_mat = float(bond_record.get("remaining_maturity_years") or 5.0)
    target_coupon = float(bond_record.get("coupon_rate") or 0.07)
    target_type = str(bond_record.get("bond_type") or "Corporate")

    candidates = pool[pool["bond_id"] != target_id].copy()
    if candidates.empty:
        return []

    # Distance metric across rating notch, remaining maturity, coupon, and bond type
    type_penalty = np.where(candidates["bond_type"].astype(str) == target_type, 0.0, 1.5)
    dist = (
        0.9 * np.abs(candidates["rating_ordinal"].astype(float) - target_ord)
        + 0.45 * np.abs(candidates["remaining_maturity_years"].astype(float) - target_mat)
        + 25.0 * np.abs(candidates["coupon_rate"].astype(float) - target_coupon)
        + type_penalty
    )
    candidates["similarity_distance"] = dist
    nearest = candidates.sort_values("similarity_distance").head(top_k)

    results = []
    for _, row in nearest.iterrows():
        last_pct = row["last_traded_price_pct"]
        ytm_val = row["yield_to_maturity"]
        results.append(
            {
                "bond_id": str(row["bond_id"]),
                "issuer_name": str(row["issuer_name"]),
                "bond_type": str(row["bond_type"]),
                "credit_rating": str(row["credit_rating"]),
                "coupon_rate_pct": round(float(row["coupon_rate"]) * 100.0, 2),
                "remaining_maturity_years": round(float(row["remaining_maturity_years"]), 2),
                "liquidity_indicator": str(row["liquidity_indicator"]),
                "last_traded_price_pct": None if pd.isna(last_pct) else round(float(last_pct), 2),
                "yield_to_maturity_pct": None if pd.isna(ytm_val) else round(float(ytm_val) * 100.0, 2),
                "is_synthetic": bool(row.get("is_synthetic", True)),
            }
        )
    return results


def compute_assumption_sensitivities(
    predictor: BondValuationPredictor,
    bond_record: dict[str, Any],
    base_point_pct: float,
    face_value: float,
) -> list[dict[str, Any]]:
    """Compute valuation changes under counterfactual rate, spread, and liquidity assumptions."""
    base_rf = bond_record.get("market_reference_rate")
    rf_val = float(base_rf) if base_rf is not None else 0.068
    base_spread = bond_record.get("credit_spread")
    spread_val = float(base_spread) if base_spread is not None else 0.015

    scenarios = [
        ("Benchmark Rate +50 bps", {**bond_record, "market_reference_rate": rf_val + 0.005}),
        ("Benchmark Rate -50 bps", {**bond_record, "market_reference_rate": max(0.0, rf_val - 0.005)}),
        ("Credit Spread +50 bps", {**bond_record, "credit_spread": spread_val + 0.005}),
        (
            "High Liquidity Assumption",
            {
                **bond_record,
                "liquidity_indicator": "High",
                "liquidity_score": 0.85,
                "days_since_last_trade": 5,
            },
        ),
    ]

    outputs = []
    for label, mod_rec in scenarios:
        res = predictor.predict_one(mod_rec)
        delta_pct = res.point_pct - base_point_pct
        outputs.append(
            {
                "scenario": label,
                "estimated_price": round(res.point_pct * face_value / 100.0, 2),
                "estimated_price_pct": round(res.point_pct, 3),
                "delta_price": round(delta_pct * face_value / 100.0, 2),
                "delta_pct": round(delta_pct, 3),
                "interval_95_width": round(res.width_95_pct * face_value / 100.0, 2),
            }
        )
    return outputs


def generate_valuation_narrative(
    bond_record: dict[str, Any],
    ml_out: MLValuationOutput,
    attributions: list[dict[str, Any]],
) -> str:
    """Create a plain-English, statistically accurate explanation without causal claims."""
    top_names = [a["display_name"].lower() for a in attributions[:3]]
    factors_str = ", ".join(top_names) if top_names else "coupon rate, remaining maturity, and credit rating"

    days_stale = int(ml_out.engineered_row.get("days_since_last_trade_capped", 0))
    has_trade = float(ml_out.engineered_row.get("has_last_trade", 0.0)) > 0.5
    liq_label = str(bond_record.get("liquidity_indicator") or "Low")

    parts = [
        f"In the trained {ml_out.model_name} model, the estimated fair value is most strongly "
        f"associated with {factors_str}."
    ]

    if not has_trade:
        parts.append(
            "No recent trade price was supplied, so the valuation relies on structural bond terms, "
            "observable benchmark rates, and comparable peer bonds, increasing interval width."
        )
    elif days_stale > 90:
        parts.append(
            f"Because the last observed trade occurred {days_stale} days ago under {liq_label.lower()} "
            "liquidity conditions, stale-trade risk widens the calibrated prediction interval."
        )
    else:
        parts.append(
            f"Recent trading observations ({days_stale} days old) and {liq_label.lower()} liquidity "
            "support a tighter prediction interval."
        )

    if ml_out.ood_assessment.ood_flag:
        parts.append(
            "Warning: input features lie outside the core training distribution; conformal coverage "
            "guarantees may weaken."
        )
    return " ".join(parts)
