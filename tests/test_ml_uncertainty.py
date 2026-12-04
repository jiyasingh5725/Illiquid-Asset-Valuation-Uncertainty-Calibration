"""Unit, invariant, and edge-case tests for ML pipeline, conformal prediction, and OOD."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from src.config import ROOT_DIR
from src.data_gen.synthetic_generator import generate_synthetic_datasets
from src.ml.predictor import BondValuationPredictor
from src.ml.trainer import split_time_and_instrument_aware
from src.uncertainty.conformal import SplitConformalCalibrator
from src.uncertainty.quantile_reg import QuantileRegressionSuite, pinball_loss


def test_split_has_zero_bond_overlap_and_withholds_latest_date():
    _, panel_df = generate_synthetic_datasets(n_bonds=80, seed=42)
    train_df, cal_df, test_df = split_time_and_instrument_aware(panel_df, seed=42)

    train_bonds = set(train_df["bond_id"].unique())
    cal_bonds = set(cal_df["bond_id"].unique())
    test_bonds = set(test_df["bond_id"].unique())

    assert len(train_bonds & cal_bonds) == 0
    assert len(train_bonds & test_bonds) == 0
    assert len(cal_bonds & test_bonds) == 0

    latest_date = str(sorted(panel_df["valuation_date"].astype(str).unique())[-1])
    assert latest_date not in set(train_df["valuation_date"].astype(str).unique())


def test_conformal_calibrator_finite_sample_and_insufficient_samples():
    rng = np.random.default_rng(7)
    y_cal = rng.normal(100.0, 2.0, size=120)
    y_pred_cal = np.full(120, 100.0)
    calibrator = SplitConformalCalibrator(min_cal_samples=30).fit(y_cal, y_pred_cal)

    assert calibrator.is_reliable_90_ is True
    assert calibrator.is_reliable_95_ is True

    res = calibrator.predict_intervals(np.array([98.0, 101.5]))
    assert res.calibration_status == "CALIBRATED"
    assert np.all(res.lower_95 <= res.lower_90)
    assert np.all(res.lower_90 <= np.array([98.0, 101.5]))
    assert np.all(np.array([98.0, 101.5]) <= res.upper_90)
    assert np.all(res.upper_90 <= res.upper_95)

    # Insufficient calibration sample edge case (n=10 < 19 needed for 95% finite-sample)
    small_cal = SplitConformalCalibrator(min_cal_samples=30).fit(y_cal[:10], y_pred_cal[:10])
    assert small_cal.is_reliable_95_ is False
    small_res = small_cal.predict_intervals(np.array([100.0]))
    assert small_res.calibration_status == "UNRELIABLE_INSUFFICIENT_CALIBRATION"


def test_quantile_regression_ordering_and_pinball_loss():
    rng = np.random.default_rng(11)
    X = rng.normal(0.0, 1.0, size=(120, 4))
    y = 100.0 + 2.0 * X[:, 0] + rng.normal(0.0, 1.5, size=120)

    qr = QuantileRegressionSuite(random_state=11).fit(X[:90], y[:90])
    preds = qr.predict(X[90:])

    assert np.all(preds.q025 <= preds.q050)
    assert np.all(preds.q050 <= preds.q500)
    assert np.all(preds.q500 <= preds.q950)
    assert np.all(preds.q950 <= preds.q975)
    assert pinball_loss(y[90:], preds.q500, 0.50) >= 0.0


def test_predictor_invariants_missing_inputs_and_ood(trained_models_dir: Path):
    predictor = BondValuationPredictor(models_dir=trained_models_dir)
    metrics = predictor.get_metrics()
    cov90 = metrics["calibration_diagnostics"]["overall"]["empirical_coverage_90"]
    cov95 = metrics["calibration_diagnostics"]["overall"]["empirical_coverage_95"]
    assert 0.75 <= cov90 <= 1.0
    assert 0.80 <= cov95 <= 1.0

    # Standard in-distribution bond with missing YTM & missing last trade
    sparse_bond = {
        "bond_id": "TEST-SPARSE",
        "issuer_name": "Test Issuer",
        "bond_type": "Corporate",
        "face_value": 10000.0,
        "coupon_rate": 0.08,
        "coupon_frequency": "Semiannual",
        "day_count": "Actual/Actual",
        "issue_date": date(2023, 1, 1),
        "maturity_date": date(2030, 1, 1),
        "valuation_date": date(2026, 12, 4),
        "credit_rating": "AA",
        "last_traded_price": None,
        "last_traded_date": None,
        "yield_to_maturity": None,
        "market_reference_rate": 0.069,
        "credit_spread": None,
        "liquidity_indicator": "Illiquid",
        "liquidity_score": 0.10,
        "num_historical_trades": 0,
    }
    out1 = predictor.predict_one(sparse_bond)
    out2 = predictor.predict_one(sparse_bond)

    # Reproducibility invariant
    assert out1.point_pct == pytest.approx(out2.point_pct, abs=1e-12)
    assert out1.lower_95_pct == pytest.approx(out2.lower_95_pct, abs=1e-12)
    assert out1.upper_95_pct == pytest.approx(out2.upper_95_pct, abs=1e-12)

    # Interval ordering invariant
    assert out1.lower_95_pct <= out1.lower_90_pct <= out1.point_pct <= out1.upper_90_pct <= out1.upper_95_pct
    assert out1.ood_assessment.data_sufficiency in {"LOW", "INSUFFICIENT"}

    # Extreme / unknown-rating OOD bond
    ood_bond = {
        **sparse_bond,
        "bond_id": "TEST-OOD",
        "coupon_rate": 0.35,  # extreme 35% coupon
        "maturity_date": date(2075, 1, 1),  # ~48 years maturity
        "credit_rating": "UNKNOWN_RATING",
    }
    ood_out = predictor.predict_one(ood_bond)
    assert ood_out.ood_assessment.ood_flag is True
    assert len(ood_out.ood_assessment.ood_reasons) >= 1
