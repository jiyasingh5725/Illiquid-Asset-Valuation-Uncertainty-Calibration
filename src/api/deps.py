"""FastAPI dependency providers."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.config import Settings, get_settings
from src.database.session import get_db
from src.ml.predictor import BondValuationPredictor, get_predictor

__all__ = ["get_db", "get_predictor_dep", "get_settings_dep"]


def get_settings_dep() -> Settings:
    return get_settings()


def get_predictor_dep() -> BondValuationPredictor:
    return get_predictor()
