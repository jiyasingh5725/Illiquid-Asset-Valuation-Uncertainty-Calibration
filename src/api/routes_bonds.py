"""Bond Data Management API endpoints (CRUD + CSV upload)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.bond import (
    BondCreate,
    BondListResponse,
    BondResponse,
    BondUpdate,
    CsvUploadResult,
)
from src.services.bond_service import (
    create_bond,
    delete_bond,
    get_bond_by_id,
    ingest_bonds_csv,
    list_bonds,
    update_bond,
)

router = APIRouter(prefix="/api/bonds", tags=["Bonds"])


@router.post("", response_model=BondResponse, status_code=status.HTTP_201_CREATED)
def api_create_bond(payload: BondCreate, db: Session = Depends(get_db)) -> BondResponse:
    try:
        bond = create_bond(db, payload)
        return BondResponse.model_validate(bond)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("", response_model=BondListResponse)
def api_list_bonds(
    search: str | None = Query(default=None),
    credit_rating: str | None = Query(default=None),
    liquidity_indicator: str | None = Query(default=None),
    bond_type: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BondListResponse:
    total, synthetic_count, bonds = list_bonds(
        db,
        search=search,
        credit_rating=credit_rating,
        liquidity_indicator=liquidity_indicator,
        bond_type=bond_type,
        limit=limit,
        offset=offset,
    )
    return BondListResponse(
        total=total,
        synthetic_count=synthetic_count,
        bonds=[BondResponse.model_validate(b) for b in bonds],
    )


@router.post("/upload", response_model=CsvUploadResult)
async def api_upload_bonds_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvUploadResult:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported for bond upload.",
        )
    content = await file.read()
    try:
        return ingest_bonds_csv(db, content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{bond_id}", response_model=BondResponse)
def api_get_bond(bond_id: str, db: Session = Depends(get_db)) -> BondResponse:
    bond = get_bond_by_id(db, bond_id)
    if bond is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Bond '{bond_id}' not found.")
    return BondResponse.model_validate(bond)


@router.put("/{bond_id}", response_model=BondResponse)
def api_update_bond(
    bond_id: str,
    payload: BondUpdate,
    db: Session = Depends(get_db),
) -> BondResponse:
    try:
        updated = update_bond(db, bond_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Bond '{bond_id}' not found.")
    return BondResponse.model_validate(updated)


@router.delete("/{bond_id}", status_code=status.HTTP_200_OK)
def api_delete_bond(bond_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    deleted = delete_bond(db, bond_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Bond '{bond_id}' not found.")
    return {"status": "deleted", "bond_id": bond_id}
