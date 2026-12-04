"""Inference wrapper for trained BondIQ valuation & uncertainty models."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.config import get_settings
from src.uncertainty.conformal import ConformalIntervalResult
from src.uncertainty.ood import OODAssessment


@dataclass
class MLValuationOutput:
    """Raw ML prediction, conformal intervals, quantile estimates, and OOD status."""

    model_name: str
    point_pct: float
    lower_90_pct: float
    upper_90_pct: float
    lower_95_pct: float
    upper_95_pct: float
    width_90_pct: float
    width_95_pct: float
    quantile_median_pct: float
    quantile_90_pct: tuple[float, float]
    quantile_95_pct: tuple[float, float]
    local_scale_pct: float
    dcf_proxy_pct: float
    calibration_status: str
    ood_assessment: OODAssessment
    engineered_row: pd.Series
    transformed_vector: np.ndarray


class BondValuationPredictor:
    """Loads saved BondIQ artifacts and executes inference."""

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir or get_settings().resolved_models_dir
        self._bundle: dict[str, Any] | None = None
        self._metrics: dict[str, Any] | None = None

    def is_ready(self) -> bool:
        return (self.models_dir / "bondiq_bundle.joblib").exists()

    def load(self, force: bool = False) -> dict[str, Any]:
        if self._bundle is None or force:
            bundle_path = self.models_dir / "bondiq_bundle.joblib"
            if not bundle_path.exists():
                raise FileNotFoundError(
                    f"Trained model bundle not found at {bundle_path}. Run `python -m src.train` first."
                )
            self._bundle = joblib.load(bundle_path)
        return self._bundle

    def get_metrics(self, force: bool = False) -> dict[str, Any]:
        if self._metrics is None or force:
            metrics_path = self.models_dir / "model_metrics.json"
            if not metrics_path.exists():
                raise FileNotFoundError(
                    f"Model metrics JSON not found at {metrics_path}. Run `python -m src.train` first."
                )
            self._metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        return self._metrics

    def predict_one(self, bond_record: dict[str, Any]) -> MLValuationOutput:
        bundle = self.load()
        df = pd.DataFrame([bond_record])
        eng_df = bundle["engineer"].transform(df)
        X_mat = bundle["preprocessor"].transform(eng_df)

        point_pct = float(bundle["model"].predict(X_mat)[0])
        qr_preds = bundle["quantile_suite"].predict(X_mat)
        local_scale = float(max(qr_preds.spread_90[0] / 3.29, bundle["conformal_calibrator"].min_scale))

        conf_res: ConformalIntervalResult = bundle["conformal_calibrator"].predict_intervals(
            np.array([point_pct]),
            local_scales=np.array([local_scale]),
            lower_clip=0.0,
        )
        ood: OODAssessment = bundle["ood_detector"].assess(eng_df.iloc[0])

        return MLValuationOutput(
            model_name=str(bundle["selected_model_name"]),
            point_pct=point_pct,
            lower_90_pct=float(conf_res.lower_90[0]),
            upper_90_pct=float(conf_res.upper_90[0]),
            lower_95_pct=float(conf_res.lower_95[0]),
            upper_95_pct=float(conf_res.upper_95[0]),
            width_90_pct=float(conf_res.width_90[0]),
            width_95_pct=float(conf_res.width_95[0]),
            quantile_median_pct=float(qr_preds.q500[0]),
            quantile_90_pct=(float(qr_preds.q050[0]), float(qr_preds.q950[0])),
            quantile_95_pct=(float(qr_preds.q025[0]), float(qr_preds.q975[0])),
            local_scale_pct=local_scale,
            dcf_proxy_pct=float(eng_df.iloc[0]["dcf_proxy_pct"]),
            calibration_status=conf_res.calibration_status,
            ood_assessment=ood,
            engineered_row=eng_df.iloc[0],
            transformed_vector=X_mat[0],
        )


_PREDICTOR_CACHE: dict[str, BondValuationPredictor] = {}


def get_predictor(models_dir: Path | None = None) -> BondValuationPredictor:
    resolved = str((models_dir or get_settings().resolved_models_dir).resolve())
    if resolved not in _PREDICTOR_CACHE:
        _PREDICTOR_CACHE[resolved] = BondValuationPredictor(models_dir=Path(resolved))
    return _PREDICTOR_CACHE[resolved]
