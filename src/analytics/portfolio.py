"""Portfolio-level valuation aggregation and covariance-aware uncertainty."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from src.data_gen.synthetic_generator import RATING_ORDINAL


def _bond_pair_correlation(bond_a: dict[str, Any], bond_b: dict[str, Any]) -> float:
    """Factor-inspired cross-bond valuation-error correlation.

    Reflects shared systematic drivers in illiquid fixed-income markets:
    - Macro interest-rate curve exposure (duration similarity)
    - Sector / bond-type spread co-movement
    - Credit rating tier proximity
    - Common issuer concentration
    """
    dur_a = float(bond_a.get("remaining_maturity_years") or 5.0)
    dur_b = float(bond_b.get("remaining_maturity_years") or 5.0)
    dur_sim = math.exp(-abs(dur_a - dur_b) / 8.0)
    rho = 0.25 + 0.25 * dur_sim

    if str(bond_a.get("bond_type", "")) == str(bond_b.get("bond_type", "")):
        rho += 0.12

    ord_a = RATING_ORDINAL.get(str(bond_a.get("credit_rating", "BBB")).upper(), 9)
    ord_b = RATING_ORDINAL.get(str(bond_b.get("credit_rating", "BBB")).upper(), 9)
    if abs(ord_a - ord_b) <= 2:
        rho += 0.12

    if (
        bond_a.get("issuer_name")
        and str(bond_a.get("issuer_name")).strip().lower()
        == str(bond_b.get("issuer_name", "")).strip().lower()
    ):
        rho += 0.22

    return float(min(max(rho, 0.10), 0.90))


def aggregate_portfolio_uncertainty(
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate bond-wise valuations and compute correlation-aware portfolio uncertainty.

    Each item must contain:
      - quantity (float, default 1.0)
      - estimated_fair_value (float)
      - interval_95_lower (float)
      - interval_95_upper (float)
      - interval_90_lower (float)
      - interval_90_upper (float)
      - remaining_maturity_years, bond_type, credit_rating, issuer_name
      - data_sufficiency, ood_flag
    """
    n = len(items)
    if n == 0:
        return {
            "total_bonds": 0,
            "total_estimated_value": 0.0,
            "correlation_adjusted_95_lower": 0.0,
            "correlation_adjusted_95_upper": 0.0,
            "correlation_adjusted_95_width": 0.0,
            "correlation_adjusted_90_lower": 0.0,
            "correlation_adjusted_90_upper": 0.0,
            "naive_independent_95_width": 0.0,
            "fully_correlated_95_width": 0.0,
            "average_pairwise_correlation": 0.0,
            "insufficient_data_count": 0,
            "wide_interval_count": 0,
            "methodology_note": "Portfolio is empty.",
        }

    quantities = np.array([float(it.get("quantity", 1.0) or 1.0) for it in items], dtype=float)
    point_vals = np.array([float(it["estimated_fair_value"]) for it in items], dtype=float)
    total_val = float(np.sum(quantities * point_vals))

    half_95 = np.array(
        [0.5 * (float(it["interval_95_upper"]) - float(it["interval_95_lower"])) for it in items],
        dtype=float,
    )
    half_90 = np.array(
        [0.5 * (float(it["interval_90_upper"]) - float(it["interval_90_lower"])) for it in items],
        dtype=float,
    )

    # Convert 95% / 90% half-widths to position-level scale (qty * half_width)
    pos_half_95 = quantities * half_95
    pos_half_90 = quantities * half_90

    corr_mat = np.eye(n, dtype=float)
    pair_corrs: list[float] = []
    for i in range(n):
        for j in range(i + 1, n):
            rho = _bond_pair_correlation(items[i], items[j])
            corr_mat[i, j] = rho
            corr_mat[j, i] = rho
            pair_corrs.append(rho)

    # Ensure positive semidefiniteness before quadratic form
    eigvals, eigvecs = np.linalg.eigh(corr_mat)
    if np.min(eigvals) < 1e-8:
        eigvals = np.maximum(eigvals, 1e-8)
        corr_mat = eigvecs @ np.diag(eigvals) @ eigvecs.T
        d = np.sqrt(np.diag(corr_mat))
        corr_mat = corr_mat / np.outer(d, d)

    var_95 = float(pos_half_95.T @ corr_mat @ pos_half_95)
    var_90 = float(pos_half_90.T @ corr_mat @ pos_half_90)
    adj_half_95 = math.sqrt(max(var_95, 0.0))
    adj_half_90 = math.sqrt(max(var_90, 0.0))

    naive_half_95 = float(np.sqrt(np.sum(pos_half_95**2)))
    comonotonic_half_95 = float(np.sum(pos_half_95))
    avg_rho = float(np.mean(pair_corrs)) if pair_corrs else 1.0

    # Flag wide intervals (> 6% of bond face/estimated value) & insufficient data bonds
    insufficient_count = sum(
        1 for it in items if str(it.get("data_sufficiency", "")).upper() in {"LOW", "INSUFFICIENT"}
    )
    wide_count = sum(
        1
        for it in items
        if (float(it["interval_95_upper"]) - float(it["interval_95_lower"]))
        / max(float(it["estimated_fair_value"]), 1.0)
        > 0.06
    )

    return {
        "total_bonds": n,
        "total_estimated_value": round(total_val, 2),
        "correlation_adjusted_95_lower": round(max(0.0, total_val - adj_half_95), 2),
        "correlation_adjusted_95_upper": round(total_val + adj_half_95, 2),
        "correlation_adjusted_95_width": round(2.0 * adj_half_95, 2),
        "correlation_adjusted_90_lower": round(max(0.0, total_val - adj_half_90), 2),
        "correlation_adjusted_90_upper": round(total_val + adj_half_90, 2),
        "naive_independent_95_width": round(2.0 * naive_half_95, 2),
        "fully_correlated_95_width": round(2.0 * comonotonic_half_95, 2),
        "average_pairwise_correlation": round(avg_rho, 4),
        "insufficient_data_count": insufficient_count,
        "wide_interval_count": wide_count,
        "methodology_note": (
            "Portfolio uncertainty accounts for cross-bond error covariance using a factor-based "
            "correlation matrix driven by duration proximity, bond sector/type, credit rating tier, "
            "and issuer overlap (avg pairwise rho="
            f"{avg_rho:.2f}). Individual bond intervals are NOT treated as independent; the naive "
            "independent width and comonotonic upper bound are both reported for reference."
        ),
    }
