"""Machine learning training, feature engineering, and inference package."""

from src.ml.features import (
    CATEGORICAL_FEATURES,
    FEATURE_DISPLAY_NAMES,
    NUMERIC_FEATURES,
    BondFeatureEngineer,
    build_preprocessor,
)
from src.ml.predictor import BondValuationPredictor, MLValuationOutput, get_predictor
from src.ml.trainer import split_time_and_instrument_aware, train_and_evaluate

__all__ = [
    "BondFeatureEngineer",
    "BondValuationPredictor",
    "CATEGORICAL_FEATURES",
    "FEATURE_DISPLAY_NAMES",
    "MLValuationOutput",
    "NUMERIC_FEATURES",
    "build_preprocessor",
    "get_predictor",
    "split_time_and_instrument_aware",
    "train_and_evaluate",
]
