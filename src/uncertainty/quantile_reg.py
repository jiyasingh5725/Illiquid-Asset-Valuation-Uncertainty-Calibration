"""Quantile Regression models with guaranteed quantile ordering and pinball loss evaluation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor

QUANTILE_LEVELS: tuple[float, ...] = (0.025, 0.05, 0.50, 0.95, 0.975)


def pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, alpha: float) -> float:
    """Compute mean pinball (quantile) loss for quantile level alpha in (0, 1)."""
    err = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    return float(np.mean(np.maximum(alpha * err, (alpha - 1.0) * err)))


@dataclass(frozen=True)
class QuantilePrediction:
    """Ordered quantile predictions for 90% and 95% intervals plus median."""

    q025: np.ndarray
    q050: np.ndarray
    q500: np.ndarray
    q950: np.ndarray
    q975: np.ndarray

    @property
    def spread_90(self) -> np.ndarray:
        return np.maximum(self.q950 - self.q050, 0.0)

    @property
    def spread_95(self) -> np.ndarray:
        return np.maximum(self.q975 - self.q025, 0.0)


class QuantileRegressionSuite:
    """Fits Gradient Boosting quantile regressors and enforces non-crossing intervals."""

    def __init__(self, random_state: int = 42) -> None:
        self.random_state = random_state
        self.models: dict[float, GradientBoostingRegressor] = {}

    def fit(self, X_transformed: np.ndarray, y_train: np.ndarray) -> "QuantileRegressionSuite":
        y_arr = np.asarray(y_train, dtype=float)
        for q in QUANTILE_LEVELS:
            model = GradientBoostingRegressor(
                loss="quantile",
                alpha=q,
                n_estimators=180,
                max_depth=3,
                learning_rate=0.05,
                subsample=0.85,
                min_samples_leaf=8,
                random_state=self.random_state,
            )
            model.fit(X_transformed, y_arr)
            self.models[q] = model
        return self

    def predict(self, X_transformed: np.ndarray) -> QuantilePrediction:
        if not self.models:
            raise RuntimeError("QuantileRegressionSuite must be fitted before calling predict.")

        raw = np.column_stack([self.models[q].predict(X_transformed) for q in QUANTILE_LEVELS])
        # Enforce non-crossing quantiles via row-wise sorting
        ordered = np.sort(raw, axis=1)
        return QuantilePrediction(
            q025=ordered[:, 0],
            q050=ordered[:, 1],
            q500=ordered[:, 2],
            q950=ordered[:, 3],
            q975=ordered[:, 4],
        )

    def evaluate(self, X_transformed: np.ndarray, y_true: np.ndarray) -> dict[str, float]:
        preds = self.predict(X_transformed)
        y_arr = np.asarray(y_true, dtype=float)
        losses = {
            "pinball_q025": pinball_loss(y_arr, preds.q025, 0.025),
            "pinball_q050": pinball_loss(y_arr, preds.q050, 0.05),
            "pinball_q500": pinball_loss(y_arr, preds.q500, 0.50),
            "pinball_q950": pinball_loss(y_arr, preds.q950, 0.95),
            "pinball_q975": pinball_loss(y_arr, preds.q975, 0.975),
        }
        mean_pinball = float(np.mean(list(losses.values())))
        cov_90 = float(np.mean((y_arr >= preds.q050) & (y_arr <= preds.q950)))
        cov_95 = float(np.mean((y_arr >= preds.q025) & (y_arr <= preds.q975)))
        return {
            **losses,
            "mean_pinball_loss": mean_pinball,
            "qr_empirical_coverage_90": cov_90,
            "qr_empirical_coverage_95": cov_95,
            "qr_mean_width_90": float(np.mean(preds.spread_90)),
            "qr_mean_width_95": float(np.mean(preds.spread_95)),
        }
