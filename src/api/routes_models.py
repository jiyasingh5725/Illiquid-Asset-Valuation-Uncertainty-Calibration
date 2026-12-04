"""Model performance, model comparison, overview summary, and health endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.api.deps import get_db, get_predictor_dep, get_settings_dep
from src.config import Settings
from src.database.orm_models import BondORM, ValuationRecordORM
from src.ml.predictor import BondValuationPredictor
from src.schemas.models import HealthResponse, OverviewSummaryResponse
from src.services.valuation_service import get_overview_summary

router = APIRouter(tags=["Models & System"])


@router.get("/api/health", response_model=HealthResponse)
def api_health(
    db: Session = Depends(get_db),
    predictor: BondValuationPredictor = Depends(get_predictor_dep),
    settings: Settings = Depends(get_settings_dep),
) -> HealthResponse:
    total_bonds = db.scalar(select(func.count()).select_from(BondORM)) or 0
    total_vals = db.scalar(select(func.count()).select_from(ValuationRecordORM)) or 0
    selected = None
    if predictor.is_ready():
        try:
            selected = predictor.get_metrics().get("selected_model")
        except Exception:
            selected = None

    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        model_ready=predictor.is_ready(),
        selected_model=selected,
        database_connected=True,
        total_bonds_in_db=int(total_bonds),
        total_valuations_in_db=int(total_vals),
    )


@router.get("/api/models/performance")
def api_model_performance(
    predictor: BondValuationPredictor = Depends(get_predictor_dep),
) -> dict[str, Any]:
    if not predictor.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model artifacts not found. Run `python -m src.train` first.",
        )
    return predictor.get_metrics()


@router.get("/api/models/comparison")
def api_model_comparison(
    predictor: BondValuationPredictor = Depends(get_predictor_dep),
) -> dict[str, Any]:
    if not predictor.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model artifacts not found. Run `python -m src.train` first.",
        )
    metrics = predictor.get_metrics()
    return {
        "selected_model": metrics["selected_model"],
        "dataset_summary": metrics["dataset_summary"],
        "comparison": metrics["model_comparison"],
        "quantile_regression_metrics": metrics["quantile_regression_metrics"],
        "calibration_diagnostics": metrics["calibration_diagnostics"],
    }


@router.get("/api/overview", response_model=OverviewSummaryResponse)
def api_overview(
    db: Session = Depends(get_db),
    predictor: BondValuationPredictor = Depends(get_predictor_dep),
) -> OverviewSummaryResponse:
    return get_overview_summary(db, predictor)
