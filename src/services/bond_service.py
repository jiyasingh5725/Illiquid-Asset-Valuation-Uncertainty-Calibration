"""Business logic for Bond CRUD, CSV ingestion, and synthetic catalog seeding."""

from __future__ import annotations

import io
import json
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from src.data_gen.synthetic_generator import save_synthetic_datasets
from src.database.orm_models import BondORM, HistoricalTransactionORM
from src.pricing.conventions import CouponFrequency, DayCountConvention
from src.schemas.bond import BondCreate, BondResponse, BondUpdate, CsvUploadResult


def _parse_optional_float(val: Any) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)) or pd.isna(val):
        return None
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none", "null", "na"}:
        return None
    return float(s)


def _parse_optional_date(val: Any) -> date | None:
    if val is None or (isinstance(val, float) and pd.isna(val)) or pd.isna(val):
        return None
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none", "null", "na"}:
        return None
    return date.fromisoformat(s[:10])


def seed_synthetic_bonds_if_empty(db: Session, data_path: Path, seed: int = 42) -> int:
    """Seed the database with clearly-tagged synthetic bonds if empty."""
    existing_count = db.scalar(select(func.count()).select_from(BondORM)) or 0
    if existing_count > 0:
        return 0

    if not data_path.exists():
        save_synthetic_datasets(
            catalog_path=data_path,
            panel_path=data_path.parent / "synthetic_panel.csv",
            n_bonds=160,
            seed=seed,
        )

    df = pd.read_csv(data_path)
    inserted = 0
    for _, row in df.iterrows():
        bond = BondORM(
            bond_id=str(row["bond_id"]),
            issuer_name=str(row["issuer_name"]),
            bond_type=str(row.get("bond_type", "Corporate")),
            face_value=float(row["face_value"]),
            coupon_rate=float(row["coupon_rate"]),
            coupon_frequency=str(row["coupon_frequency"]),
            day_count=str(row.get("day_count", "Actual/Actual")),
            issue_date=_parse_optional_date(row["issue_date"]) or date(2023, 1, 1),
            maturity_date=_parse_optional_date(row["maturity_date"]) or date(2030, 1, 1),
            credit_rating=str(row["credit_rating"]),
            currency=str(row.get("currency", "INR")),
            last_traded_price=_parse_optional_float(row.get("last_traded_price")),
            last_traded_date=_parse_optional_date(row.get("last_traded_date")),
            yield_to_maturity=_parse_optional_float(row.get("yield_to_maturity")),
            market_reference_rate=_parse_optional_float(row.get("market_reference_rate")),
            credit_spread=_parse_optional_float(row.get("credit_spread")),
            liquidity_indicator=str(row.get("liquidity_indicator", "Low")),
            liquidity_score=float(row.get("liquidity_score", 0.35)),
            is_synthetic=True,
            data_source=str(row.get("data_source", "synthetic_simulated")),
        )
        raw_hist = row.get("historical_transactions_json")
        if raw_hist and not pd.isna(raw_hist):
            try:
                trades = json.loads(str(raw_hist))
                for t in trades:
                    bond.transactions.append(
                        HistoricalTransactionORM(
                            trade_date=date.fromisoformat(t["trade_date"][:10]),
                            trade_price=float(t["trade_price"]),
                            trade_yield=_parse_optional_float(t.get("trade_yield")),
                            volume=_parse_optional_float(t.get("volume")),
                            is_synthetic=True,
                        )
                    )
            except Exception:
                pass
        db.add(bond)
        inserted += 1

    db.commit()
    return inserted


def list_bonds(
    db: Session,
    search: str | None = None,
    credit_rating: str | None = None,
    liquidity_indicator: str | None = None,
    bond_type: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[int, int, list[BondORM]]:
    """Return filtered list of bonds along with total count and synthetic count."""
    stmt = select(BondORM).options(selectinload(BondORM.transactions))
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            (BondORM.bond_id.ilike(q))
            | (BondORM.issuer_name.ilike(q))
            | (BondORM.credit_rating.ilike(q))
        )
    if credit_rating:
        stmt = stmt.where(BondORM.credit_rating == credit_rating.strip().upper())
    if liquidity_indicator:
        stmt = stmt.where(BondORM.liquidity_indicator == liquidity_indicator.strip().title())
    if bond_type:
        stmt = stmt.where(BondORM.bond_type == bond_type.strip().title())

    all_matching = list(db.scalars(stmt.order_by(BondORM.bond_id.asc())).all())
    total = len(all_matching)
    synthetic_count = sum(1 for b in all_matching if b.is_synthetic)
    return total, synthetic_count, all_matching[offset : offset + limit]


def get_bond_by_id(db: Session, bond_id: str) -> BondORM | None:
    stmt = (
        select(BondORM)
        .options(selectinload(BondORM.transactions))
        .where(BondORM.bond_id == bond_id)
    )
    return db.scalar(stmt)


def create_bond(db: Session, payload: BondCreate) -> BondORM:
    # Validate pricing conventions up front
    CouponFrequency.parse(payload.coupon_frequency)
    DayCountConvention.parse(payload.day_count)

    existing = get_bond_by_id(db, payload.bond_id)
    if existing is not None:
        raise ValueError(f"Bond '{payload.bond_id}' already exists.")

    data = payload.model_dump(exclude={"transactions"})
    bond = BondORM(**data)
    for tx in payload.transactions:
        bond.transactions.append(HistoricalTransactionORM(**tx.model_dump()))
    db.add(bond)
    db.commit()
    db.refresh(bond)
    return get_bond_by_id(db, bond.bond_id) or bond


def update_bond(db: Session, bond_id: str, payload: BondUpdate) -> BondORM | None:
    bond = get_bond_by_id(db, bond_id)
    if bond is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if "coupon_frequency" in updates and updates["coupon_frequency"] is not None:
        CouponFrequency.parse(updates["coupon_frequency"])
    if "day_count" in updates and updates["day_count"] is not None:
        DayCountConvention.parse(updates["day_count"])

    new_issue = updates.get("issue_date", bond.issue_date)
    new_mat = updates.get("maturity_date", bond.maturity_date)
    if new_mat <= new_issue:
        raise ValueError("maturity_date must be strictly after issue_date.")

    for k, v in updates.items():
        setattr(bond, k, v)

    db.commit()
    db.refresh(bond)
    return get_bond_by_id(db, bond_id)


def delete_bond(db: Session, bond_id: str) -> bool:
    bond = get_bond_by_id(db, bond_id)
    if bond is None:
        return False
    db.delete(bond)
    db.commit()
    return True


def ingest_bonds_csv(db: Session, raw_bytes: bytes) -> CsvUploadResult:
    """Parse and validate an uploaded CSV file of bonds, upserting valid rows."""
    if not raw_bytes.strip():
        raise ValueError("Uploaded CSV file is empty.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise ValueError(f"Could not parse CSV file: {exc}") from exc

    required_cols = {"bond_id", "issuer_name", "face_value", "coupon_rate", "issue_date", "maturity_date"}
    missing_cols = required_cols - {c.strip() for c in df.columns}
    if missing_cols:
        raise ValueError(
            f"CSV is missing required columns: {sorted(missing_cols)}. "
            f"Required columns: {sorted(required_cols)}."
        )

    df.columns = [c.strip() for c in df.columns]
    uploaded_count = 0
    updated_count = 0
    rejected_count = 0
    errors: list[dict[str, str]] = []
    saved_bonds: list[BondResponse] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # header is row 1
        try:
            bond_id = str(row["bond_id"]).strip()
            if not bond_id or bond_id.lower() == "nan":
                raise ValueError("bond_id is empty.")

            payload = BondCreate(
                bond_id=bond_id,
                issuer_name=str(row["issuer_name"]).strip(),
                bond_type=str(row.get("bond_type", "Corporate") if not pd.isna(row.get("bond_type")) else "Corporate").strip(),
                face_value=float(row["face_value"]),
                coupon_rate=float(row["coupon_rate"]),
                coupon_frequency=str(row.get("coupon_frequency", "Semiannual") if not pd.isna(row.get("coupon_frequency")) else "Semiannual").strip(),
                day_count=str(row.get("day_count", "Actual/Actual") if not pd.isna(row.get("day_count")) else "Actual/Actual").strip(),
                issue_date=_parse_optional_date(row["issue_date"]),  # type: ignore[arg-type]
                maturity_date=_parse_optional_date(row["maturity_date"]),  # type: ignore[arg-type]
                credit_rating=str(row.get("credit_rating", "BBB") if not pd.isna(row.get("credit_rating")) else "BBB").strip().upper(),
                currency=str(row.get("currency", "INR") if not pd.isna(row.get("currency")) else "INR").strip().upper(),
                last_traded_price=_parse_optional_float(row.get("last_traded_price")),
                last_traded_date=_parse_optional_date(row.get("last_traded_date")),
                yield_to_maturity=_parse_optional_float(row.get("yield_to_maturity")),
                market_reference_rate=_parse_optional_float(row.get("market_reference_rate")),
                credit_spread=_parse_optional_float(row.get("credit_spread")),
                liquidity_indicator=str(row.get("liquidity_indicator", "Low") if not pd.isna(row.get("liquidity_indicator")) else "Low").strip().title(),  # type: ignore[arg-type]
                liquidity_score=_parse_optional_float(row.get("liquidity_score")),
                is_synthetic=bool(row.get("is_synthetic", False)) if "is_synthetic" in row and not pd.isna(row.get("is_synthetic")) else False,
                data_source=str(row.get("data_source", "csv_upload") if not pd.isna(row.get("data_source")) else "csv_upload"),
            )
            CouponFrequency.parse(payload.coupon_frequency)
            DayCountConvention.parse(payload.day_count)

            existing = get_bond_by_id(db, payload.bond_id)
            if existing is not None:
                for k, v in payload.model_dump(exclude={"transactions", "bond_id"}).items():
                    setattr(existing, k, v)
                db.commit()
                db.refresh(existing)
                saved_bonds.append(BondResponse.model_validate(existing))
                updated_count += 1
            else:
                created = create_bond(db, payload)
                saved_bonds.append(BondResponse.model_validate(created))
                uploaded_count += 1
        except Exception as exc:
            db.rollback()
            rejected_count += 1
            errors.append({"row": str(row_num), "bond_id": str(row.get("bond_id", "")), "error": str(exc)})

    return CsvUploadResult(
        uploaded_count=uploaded_count,
        updated_count=updated_count,
        rejected_count=rejected_count,
        errors=errors,
        bonds=saved_bonds,
    )
