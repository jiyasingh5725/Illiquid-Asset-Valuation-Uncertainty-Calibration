"""Valuation & Portfolio Batch Valuation API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.deps import get_db, get_predictor_dep
from src.ml.predictor import BondValuationPredictor
from src.schemas.valuation import (
    BatchValuationRequest,
    BatchValuationResponse,
    ValuationReportResponse,
    ValuationRequest,
)
from src.services.valuation_service import (
    calculate_batch_valuation,
    calculate_single_valuation,
    get_valuation_by_id,
)

router = APIRouter(prefix="/api/valuation", tags=["Valuation"])


@router.post("/calculate", response_model=ValuationReportResponse)
def api_calculate_valuation(
    payload: ValuationRequest,
    db: Session = Depends(get_db),
    predictor: BondValuationPredictor = Depends(get_predictor_dep),
) -> ValuationReportResponse:
    if not predictor.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML model artifacts are not trained yet. Run `python -m src.train`.",
        )
    if payload.bond_id and not payload.issue_date and not payload.maturity_date:
        # Verify existence when only bond_id is given
        from src.services.bond_service import get_bond_by_id

        if get_bond_by_id(db, payload.bond_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Bond '{payload.bond_id}' not found in database.",
            )
    try:
        return calculate_single_valuation(db, payload, predictor)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/batch", response_model=BatchValuationResponse)
def api_calculate_batch(
    payload: BatchValuationRequest,
    db: Session = Depends(get_db),
    predictor: BondValuationPredictor = Depends(get_predictor_dep),
) -> BatchValuationResponse:
    if not predictor.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML model artifacts are not trained yet. Run `python -m src.train`.",
        )
    try:
        return calculate_batch_valuation(db, payload, predictor)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{valuation_id}", response_model=ValuationReportResponse)
def api_get_valuation(valuation_id: str, db: Session = Depends(get_db)) -> ValuationReportResponse:
    report = get_valuation_by_id(db, valuation_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Valuation report '{valuation_id}' not found.",
        )
    return report
