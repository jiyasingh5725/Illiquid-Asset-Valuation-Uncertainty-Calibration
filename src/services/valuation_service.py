"""Orchestration service combining deterministic pricing, ML, conformal uncertainty, and explainability."""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from src.analytics.portfolio import aggregate_portfolio_uncertainty
from src.data_gen.synthetic_generator import DEFAULT_AS_OF_DATE
from src.database.orm_models import BondORM, ValuationRecordORM
from src.explainability.explainer import (
    compute_assumption_sensitivities,
    compute_local_attributions,
    find_comparable_bonds,
    generate_valuation_narrative,
)
from src.ml.predictor import BondValuationPredictor
from src.pricing import (
    BondPricingInput,
    MissingMarketRateError,
    price_bond,
    verify_with_quantlib,
)
from src.schemas.models import OverviewSummaryResponse
from src.schemas.valuation import (
    BatchValuationRequest,
    BatchValuationResponse,
    PortfolioBondSummary,
    ValuationReportResponse,
    ValuationRequest,
)
from src.services.bond_service import get_bond_by_id


def _merge_with_db_bond(req: ValuationRequest, db_bond: BondORM | None) -> dict[str, Any]:
    val_date = req.valuation_date or DEFAULT_AS_OF_DATE
    if db_bond is not None:
        issue_dt = req.issue_date or db_bond.issue_date
        mat_dt = req.maturity_date or db_bond.maturity_date
        last_price = req.last_traded_price if req.last_traded_price is not None else db_bond.last_traded_price
        last_date = req.last_traded_date if req.last_traded_date is not None else db_bond.last_traded_date
        ytm = req.yield_to_maturity if req.yield_to_maturity is not None else db_bond.yield_to_maturity
        rf = req.market_reference_rate if req.market_reference_rate is not None else db_bond.market_reference_rate
        spread = req.credit_spread if req.credit_spread is not None else db_bond.credit_spread
        n_trades = max(req.num_historical_trades, len(db_bond.transactions))
        hist_prices = [t.trade_price / db_bond.face_value * 100.0 for t in db_bond.transactions]
        hist_vol = float(np.std(hist_prices)) if len(hist_prices) >= 2 else None

        return {
            "bond_id": db_bond.bond_id,
            "issuer_name": req.issuer_name if req.issuer_name != "Custom Fixed-Income Issuer" else db_bond.issuer_name,
            "bond_type": req.bond_type if req.bond_type != "Corporate" or db_bond.bond_type == "Corporate" else db_bond.bond_type,
            "face_value": db_bond.face_value if req.face_value == 10000.0 else req.face_value,
            "coupon_rate": db_bond.coupon_rate if req.coupon_rate == 0.08 and db_bond.bond_id != "BOND-001" else req.coupon_rate,
            "coupon_frequency": db_bond.coupon_frequency,
            "day_count": db_bond.day_count,
            "issue_date": issue_dt,
            "maturity_date": mat_dt,
            "valuation_date": val_date,
            "credit_rating": db_bond.credit_rating,
            "currency": db_bond.currency,
            "last_traded_price": last_price,
            "last_traded_date": last_date,
            "yield_to_maturity": ytm,
            "market_reference_rate": rf,
            "credit_spread": spread,
            "liquidity_indicator": db_bond.liquidity_indicator,
            "liquidity_score": db_bond.liquidity_score,
            "num_historical_trades": n_trades,
            "historical_price_volatility": hist_vol,
            "is_synthetic": db_bond.is_synthetic,
        }

    issue_dt = req.issue_date or (val_date - timedelta(days=365 * 2))
    mat_dt = req.maturity_date or (val_date + timedelta(days=365 * 5))
    liq_map = {"High": 0.85, "Medium": 0.60, "Low": 0.35, "Illiquid": 0.12}
    liq_ind = req.liquidity_indicator.strip().title()
    liq_score = req.liquidity_score if req.liquidity_score is not None else liq_map.get(liq_ind, 0.35)

    return {
        "bond_id": req.bond_id or f"ADHOC-{uuid.uuid4().hex[:6].upper()}",
        "issuer_name": req.issuer_name,
        "bond_type": req.bond_type,
        "face_value": req.face_value,
        "coupon_rate": req.coupon_rate,
        "coupon_frequency": req.coupon_frequency,
        "day_count": req.day_count,
        "issue_date": issue_dt,
        "maturity_date": mat_dt,
        "valuation_date": val_date,
        "credit_rating": req.credit_rating.strip().upper(),
        "currency": req.currency.strip().upper(),
        "last_traded_price": req.last_traded_price,
        "last_traded_date": req.last_traded_date,
        "yield_to_maturity": req.yield_to_maturity,
        "market_reference_rate": req.market_reference_rate,
        "credit_spread": req.credit_spread,
        "liquidity_indicator": liq_ind,
        "liquidity_score": liq_score,
        "num_historical_trades": req.num_historical_trades,
        "historical_price_volatility": None,
        "is_synthetic": False,
    }


def _compute_direct_bond_dict(req: ValuationRequest, db_bond: BondORM | None) -> dict[str, Any]:
    """Use exact request fields when provided (or DB bond fields when bond_id is looked up)."""
    if db_bond is None:
        return _merge_with_db_bond(req, None)
    # Check if caller only passed bond_id (+ optional overrides) vs full custom payload
    fields_set = req.model_fields_set
    val_date = req.valuation_date or DEFAULT_AS_OF_DATE
    merged = {
        "bond_id": db_bond.bond_id,
        "issuer_name": req.issuer_name if "issuer_name" in fields_set else db_bond.issuer_name,
        "bond_type": req.bond_type if "bond_type" in fields_set else db_bond.bond_type,
        "face_value": req.face_value if "face_value" in fields_set else db_bond.face_value,
        "coupon_rate": req.coupon_rate if "coupon_rate" in fields_set else db_bond.coupon_rate,
        "coupon_frequency": req.coupon_frequency if "coupon_frequency" in fields_set else db_bond.coupon_frequency,
        "day_count": req.day_count if "day_count" in fields_set else db_bond.day_count,
        "issue_date": req.issue_date if "issue_date" in fields_set and req.issue_date else db_bond.issue_date,
        "maturity_date": req.maturity_date if "maturity_date" in fields_set and req.maturity_date else db_bond.maturity_date,
        "valuation_date": val_date,
        "credit_rating": req.credit_rating if "credit_rating" in fields_set else db_bond.credit_rating,
        "currency": req.currency if "currency" in fields_set else db_bond.currency,
        "last_traded_price": req.last_traded_price if "last_traded_price" in fields_set else db_bond.last_traded_price,
        "last_traded_date": req.last_traded_date if "last_traded_date" in fields_set else db_bond.last_traded_date,
        "yield_to_maturity": req.yield_to_maturity if "yield_to_maturity" in fields_set else db_bond.yield_to_maturity,
        "market_reference_rate": req.market_reference_rate if "market_reference_rate" in fields_set else db_bond.market_reference_rate,
        "credit_spread": req.credit_spread if "credit_spread" in fields_set else db_bond.credit_spread,
        "liquidity_indicator": req.liquidity_indicator if "liquidity_indicator" in fields_set else db_bond.liquidity_indicator,
        "liquidity_score": req.liquidity_score if "liquidity_score" in fields_set and req.liquidity_score is not None else db_bond.liquidity_score,
        "num_historical_trades": req.num_historical_trades if "num_historical_trades" in fields_set else len(db_bond.transactions),
        "historical_price_volatility": None,
        "is_synthetic": db_bond.is_synthetic,
    }
    hist_prices = [t.trade_price / merged["face_value"] * 100.0 for t in db_bond.transactions]
    if len(hist_prices) >= 2:
        merged["historical_price_volatility"] = float(np.std(hist_prices))
    return merged


def calculate_single_valuation(
    db: Session,
    req: ValuationRequest,
    predictor: BondValuationPredictor,
) -> ValuationReportResponse:
    """Run deterministic pricing + ML prediction + conformal intervals + explainability."""
    db_bond = get_bond_by_id(db, req.bond_id) if req.bond_id else None
    bond_rec = _compute_direct_bond_dict(req, db_bond)

    val_date: date = bond_rec["valuation_date"]
    issue_date: date = bond_rec["issue_date"]
    maturity_date: date = bond_rec["maturity_date"]
    face_value: float = float(bond_rec["face_value"])
    rem_years = max((maturity_date - val_date).days / 365.25, 0.0)
    bond_rec["remaining_maturity_years"] = rem_years

    # 1. Deterministic Financial Pricing (Module 2)
    theoretical_clean: float | None = None
    theoretical_dirty: float | None = None
    accrued_interest: float | None = None
    macaulay_dur: float | None = None
    modified_dur: float | None = None
    dv01: float | None = None
    pricing_method = "unavailable"
    discount_rate_used: float | None = None
    pricing_assumptions: list[str] = []
    cash_flows_preview: list[dict[str, Any]] = []
    ql_check: dict[str, float] | None = None

    try:
        p_inp = BondPricingInput(
            face_value=face_value,
            coupon_rate=float(bond_rec["coupon_rate"]),
            coupon_frequency=bond_rec["coupon_frequency"],
            day_count=bond_rec["day_count"],
            issue_date=issue_date,
            maturity_date=maturity_date,
            valuation_date=val_date,
            yield_to_maturity=bond_rec["yield_to_maturity"],
            market_reference_rate=bond_rec["market_reference_rate"],
            credit_spread=bond_rec["credit_spread"],
            spot_curve=req.spot_curve,
        )
        p_res = price_bond(p_inp)
        theoretical_clean = round(p_res.clean_price, 2)
        theoretical_dirty = round(p_res.dirty_price, 2)
        accrued_interest = round(p_res.accrued_interest, 2)
        macaulay_dur = round(p_res.macaulay_duration, 4)
        modified_dur = round(p_res.modified_duration, 4)
        dv01 = round(p_res.dv01, 4)
        pricing_method = p_res.pricing_method
        discount_rate_used = (
            round(p_res.discount_rate_used * 100.0, 4)
            if p_res.discount_rate_used is not None
            else None
        )
        pricing_assumptions = list(p_res.assumptions_used)
        cash_flows_preview = [
            {
                "payment_date": cf.payment_date.isoformat(),
                "year_fraction": round(cf.year_fraction, 4),
                "coupon_amount": round(cf.coupon_amount, 2),
                "principal_amount": round(cf.principal_amount, 2),
                "total_amount": round(cf.total_amount, 2),
                "discount_factor": round(cf.discount_factor, 6),
                "present_value": round(cf.present_value, 2),
            }
            for cf in p_res.cash_flows[:16]
        ]
        ql_check = verify_with_quantlib(p_inp)
    except MissingMarketRateError as exc:
        pricing_assumptions = [
            f"Deterministic DCF price omitted: {exc} (never substituting arbitrary hidden rates)."
        ]
    except Exception as exc:
        pricing_assumptions = [f"Deterministic DCF pricing warning: {exc}"]

    # 2. ML Valuation & Uncertainty Calibration (Modules 3 & 4)
    ml_out = predictor.predict_one(bond_rec)
    scale = face_value / 100.0
    est_price = round(ml_out.point_pct * scale, 2)
    low_90 = round(ml_out.lower_90_pct * scale, 2)
    high_90 = round(ml_out.upper_90_pct * scale, 2)
    low_95 = round(ml_out.lower_95_pct * scale, 2)
    high_95 = round(ml_out.upper_95_pct * scale, 2)

    # 3. Explainability (Module 5)
    bundle = predictor.load()
    metrics_json = predictor.get_metrics()
    attributions, attr_method = compute_local_attributions(bundle, ml_out.transformed_vector, top_k=8)
    comparables = find_comparable_bonds(bundle, bond_rec, top_k=5)
    sensitivities = compute_assumption_sensitivities(
        predictor=predictor,
        bond_record=bond_rec,
        base_point_pct=ml_out.point_pct,
        face_value=face_value,
    )
    narrative = generate_valuation_narrative(bond_rec, ml_out, attributions)

    cal_diag = metrics_json["calibration_diagnostics"]
    best_metrics = metrics_json["best_model_test_metrics"]
    cal_overall = cal_diag["overall"]

    days_since_trade = int(ml_out.engineered_row["days_since_last_trade_capped"])
    has_last_trade = float(ml_out.engineered_row["has_last_trade"]) > 0.5
    last_trade_desc = (
        f"{days_since_trade} days ago ({bond_rec['last_traded_date']})"
        if has_last_trade and bond_rec.get("last_traded_date")
        else ("No recent trade recorded" if not has_last_trade else f"{days_since_trade} days ago")
    )

    valuation_id = f"VAL-{uuid.uuid4().hex[:10].upper()}"
    now = datetime.now(timezone.utc)

    ml_assumptions = [
        f"ML Point Estimator: {ml_out.model_name} trained on synthetic multi-date bond panel.",
        f"Uncertainty Method: Normalized Split Conformal Prediction (n_cal={cal_diag['calibration_samples']}).",
        "A 95% prediction interval is a long-run marginal coverage guarantee under exchangeability, "
        "NOT a 95% probability that this specific point estimate is exact.",
    ]

    report = ValuationReportResponse(
        valuation_id=valuation_id,
        generated_at=now,
        valuation_date=val_date,
        is_synthetic_input=bool(bond_rec["is_synthetic"]),
        currency=bond_rec["currency"],
        estimated_fair_value=est_price,
        face_value=face_value,
        estimated_price_pct=round(ml_out.point_pct, 3),
        interval_90_lower=low_90,
        interval_90_upper=high_90,
        interval_90_width=round(high_90 - low_90, 2),
        interval_95_lower=low_95,
        interval_95_upper=high_95,
        interval_95_width=round(high_95 - low_95, 2),
        quantile_median_price=round(ml_out.quantile_median_pct * scale, 2),
        quantile_90_interval=(
            round(ml_out.quantile_90_pct[0] * scale, 2),
            round(ml_out.quantile_90_pct[1] * scale, 2),
        ),
        quantile_95_interval=(
            round(ml_out.quantile_95_pct[0] * scale, 2),
            round(ml_out.quantile_95_pct[1] * scale, 2),
        ),
        bond_info={
            "bond_id": bond_rec["bond_id"],
            "issuer_name": bond_rec["issuer_name"],
            "bond_type": bond_rec["bond_type"],
            "coupon_rate_pct": round(float(bond_rec["coupon_rate"]) * 100.0, 3),
            "coupon_frequency": bond_rec["coupon_frequency"],
            "day_count": bond_rec["day_count"],
            "issue_date": issue_date.isoformat(),
            "maturity_date": maturity_date.isoformat(),
            "remaining_maturity_years": round(rem_years, 2),
            "credit_rating": bond_rec["credit_rating"],
            "last_traded_price": bond_rec["last_traded_price"],
            "last_traded_date": bond_rec["last_traded_date"].isoformat()
            if isinstance(bond_rec.get("last_traded_date"), date)
            else bond_rec.get("last_traded_date"),
            "last_traded_recency": last_trade_desc,
            "is_synthetic": bool(bond_rec["is_synthetic"]),
        },
        uncertainty_analysis={
            "liquidity_indicator": bond_rec["liquidity_indicator"],
            "liquidity_score": round(float(bond_rec["liquidity_score"]), 3),
            "data_availability": ml_out.ood_assessment.data_sufficiency,
            "model_reliability": ml_out.ood_assessment.reliability_label,
            "calibration_status": ml_out.calibration_status,
            "ood_flag": ml_out.ood_assessment.ood_flag,
            "ood_score": round(ml_out.ood_assessment.ood_score, 3),
            "ood_threshold": round(ml_out.ood_assessment.ood_threshold, 3),
            "ood_reasons": list(ml_out.ood_assessment.ood_reasons),
            "warnings": list(ml_out.ood_assessment.warnings),
            "statistical_disclaimer": cal_diag["statistical_disclaimer"],
        },
        model_explanation={
            "narrative": narrative,
            "attribution_method": attr_method,
            "influential_factors": attributions,
            "comparable_bonds": comparables,
            "sensitivity_analysis": sensitivities,
            "important_assumptions": pricing_assumptions + ml_assumptions,
        },
        financial_valuation={
            "theoretical_clean_price": theoretical_clean,
            "theoretical_dirty_price": theoretical_dirty,
            "accrued_interest": accrued_interest,
            "ml_estimated_fair_value": est_price,
            "difference_ml_minus_theoretical": (
                round(est_price - theoretical_clean, 2)
                if theoretical_clean is not None
                else None
            ),
            "difference_pct": (
                round((est_price - theoretical_clean) / theoretical_clean * 100.0, 3)
                if theoretical_clean and theoretical_clean > 0
                else None
            ),
            "pricing_method": pricing_method,
            "discount_rate_used_pct": discount_rate_used,
            "macaulay_duration": macaulay_dur,
            "modified_duration": modified_dur,
            "dv01": dv01,
            "quantlib_cross_check": ql_check,
            "cash_flows_preview": cash_flows_preview,
        },
        model_performance={
            "selected_model": metrics_json["selected_model"],
            "mae_pct_of_face": best_metrics["mae"],
            "rmse_pct_of_face": best_metrics["rmse"],
            "r2": best_metrics["r2"],
            "mape_pct": best_metrics["mape_pct"],
            "empirical_coverage_90": cal_overall["empirical_coverage_90"],
            "empirical_coverage_95": cal_overall["empirical_coverage_95"],
            "mean_width_90_pct": cal_overall["mean_width_90"],
            "mean_width_95_pct": cal_overall["mean_width_95"],
            "synthetic_data_note": metrics_json["dataset_summary"]["synthetic_disclaimer"],
        },
    )

    if req.save_report:
        db_record = ValuationRecordORM(
            valuation_id=valuation_id,
            bond_id=bond_rec["bond_id"],
            issuer_name=bond_rec["issuer_name"],
            valuation_date=val_date,
            face_value=face_value,
            estimated_fair_value=est_price,
            theoretical_price=theoretical_clean,
            interval_90_lower=low_90,
            interval_90_upper=high_90,
            interval_95_lower=low_95,
            interval_95_upper=high_95,
            model_name=ml_out.model_name,
            calibration_status=ml_out.calibration_status,
            ood_flag=ml_out.ood_assessment.ood_flag,
            report_json=report.model_dump_json(),
        )
        db.add(db_record)
        db.commit()

    return report


def get_valuation_by_id(db: Session, valuation_id: str) -> ValuationReportResponse | None:
    rec = db.scalar(
        select(ValuationRecordORM).where(ValuationRecordORM.valuation_id == valuation_id)
    )
    if rec is None:
        return None
    return ValuationReportResponse.model_validate_json(rec.report_json)


def calculate_batch_valuation(
    db: Session,
    req: BatchValuationRequest,
    predictor: BondValuationPredictor,
) -> BatchValuationResponse:
    """Value a portfolio of bonds and compute covariance-adjusted portfolio uncertainty."""
    val_date = req.valuation_date or DEFAULT_AS_OF_DATE
    work_items: list[tuple[ValuationRequest, float]] = []

    if req.bonds:
        for b in req.bonds:
            b_copy = b.model_copy(update={"valuation_date": b.valuation_date or val_date})
            work_items.append((b_copy, b.quantity))
    elif req.bond_ids:
        for bid in req.bond_ids:
            work_items.append((ValuationRequest(bond_id=bid, valuation_date=val_date), 1.0))
    else:
        raise ValueError("Provide either 'bond_ids' or 'bonds' in batch valuation request.")

    summaries: list[PortfolioBondSummary] = []
    agg_inputs: list[dict[str, Any]] = []

    for v_req, qty in work_items:
        rep = calculate_single_valuation(db, v_req, predictor)
        pos_val = round(rep.estimated_fair_value * qty, 2)
        summaries.append(
            PortfolioBondSummary(
                bond_id=rep.bond_info["bond_id"],
                issuer_name=rep.bond_info["issuer_name"],
                bond_type=rep.bond_info["bond_type"],
                credit_rating=rep.bond_info["credit_rating"],
                currency=rep.currency,
                quantity=qty,
                face_value=rep.face_value,
                estimated_fair_value=rep.estimated_fair_value,
                position_value=pos_val,
                interval_90_lower=rep.interval_90_lower,
                interval_90_upper=rep.interval_90_upper,
                interval_95_lower=rep.interval_95_lower,
                interval_95_upper=rep.interval_95_upper,
                interval_95_width=rep.interval_95_width,
                data_sufficiency=rep.uncertainty_analysis["data_availability"],
                ood_flag=rep.uncertainty_analysis["ood_flag"],
                liquidity_indicator=rep.uncertainty_analysis["liquidity_indicator"],
                valuation_id=rep.valuation_id,
            )
        )
        agg_inputs.append(
            {
                "quantity": qty,
                "estimated_fair_value": rep.estimated_fair_value,
                "interval_90_lower": rep.interval_90_lower,
                "interval_90_upper": rep.interval_90_upper,
                "interval_95_lower": rep.interval_95_lower,
                "interval_95_upper": rep.interval_95_upper,
                "remaining_maturity_years": rep.bond_info["remaining_maturity_years"],
                "bond_type": rep.bond_info["bond_type"],
                "credit_rating": rep.bond_info["credit_rating"],
                "issuer_name": rep.bond_info["issuer_name"],
                "data_sufficiency": rep.uncertainty_analysis["data_availability"],
                "ood_flag": rep.uncertainty_analysis["ood_flag"],
            }
        )

    portfolio_summary = aggregate_portfolio_uncertainty(agg_inputs)

    # Distribution buckets by estimated % of face
    pcts = [round(it.estimated_fair_value / it.face_value * 100.0, 2) for it in summaries]
    buckets = [
        {"range": "< 90%", "count": sum(1 for p in pcts if p < 90.0)},
        {"range": "90% - 95%", "count": sum(1 for p in pcts if 90.0 <= p < 95.0)},
        {"range": "95% - 100%", "count": sum(1 for p in pcts if 95.0 <= p < 100.0)},
        {"range": "100% - 105%", "count": sum(1 for p in pcts if 100.0 <= p < 105.0)},
        {"range": ">= 105%", "count": sum(1 for p in pcts if p >= 105.0)},
    ]

    return BatchValuationResponse(
        generated_at=datetime.now(timezone.utc),
        valuation_date=val_date,
        portfolio_summary=portfolio_summary,
        items=summaries,
        distribution_buckets=buckets,
    )


def get_overview_summary(db: Session, predictor: BondValuationPredictor) -> OverviewSummaryResponse:
    """Build real-time overview dashboard summary backed by DB + trained model metrics."""
    bonds = list(db.scalars(select(BondORM)).all())
    total_bonds = len(bonds)
    synthetic_bonds = sum(1 for b in bonds if b.is_synthetic)
    high_uncertainty_count = sum(
        1 for b in bonds if b.liquidity_indicator in {"Low", "Illiquid"} or b.yield_to_maturity is None
    )

    liq_counts: dict[str, int] = {"High": 0, "Medium": 0, "Low": 0, "Illiquid": 0}
    for b in bonds:
        liq_counts[b.liquidity_indicator] = liq_counts.get(b.liquidity_indicator, 0) + 1
    liquidity_breakdown = [{"liquidity": k, "count": v} for k, v in liq_counts.items()]

    # Seed initial benchmark valuation for BOND-001 if no valuation records exist yet
    val_count = db.scalar(select(func.count()).select_from(ValuationRecordORM)) or 0
    if val_count == 0 and total_bonds > 0 and predictor.is_ready():
        for seed_id in ["BOND-001", "BOND-002", "BOND-003", "BOND-004", "BOND-005"]:
            if get_bond_by_id(db, seed_id) is not None:
                calculate_single_valuation(
                    db,
                    ValuationRequest(bond_id=seed_id, save_report=True),
                    predictor,
                )

    recent_recs = list(
        db.scalars(
            select(ValuationRecordORM).order_by(desc(ValuationRecordORM.created_at)).limit(10)
        ).all()
    )
    total_vals = db.scalar(select(func.count()).select_from(ValuationRecordORM)) or 0
    avg_val = db.scalar(select(func.avg(ValuationRecordORM.estimated_fair_value))) or 0.0

    # Valuation distribution across catalog (compute fast batch ML predictions if small or from recent)
    dist_bins = {"< 90%": 0, "90-95%": 0, "95-100%": 0, "100-105%": 0, "> 105%": 0}
    if predictor.is_ready() and total_bonds > 0:
        est_vals: list[float] = []
        for b in bonds[:80]:
            try:
                out = predictor.predict_one(
                    {
                        "bond_id": b.bond_id,
                        "issuer_name": b.issuer_name,
                        "bond_type": b.bond_type,
                        "face_value": b.face_value,
                        "coupon_rate": b.coupon_rate,
                        "coupon_frequency": b.coupon_frequency,
                        "day_count": b.day_count,
                        "issue_date": b.issue_date,
                        "maturity_date": b.maturity_date,
                        "valuation_date": DEFAULT_AS_OF_DATE,
                        "remaining_maturity_years": max((b.maturity_date - DEFAULT_AS_OF_DATE).days / 365.25, 0.1),
                        "credit_rating": b.credit_rating,
                        "last_traded_price": b.last_traded_price,
                        "last_traded_date": b.last_traded_date,
                        "yield_to_maturity": b.yield_to_maturity,
                        "market_reference_rate": b.market_reference_rate,
                        "credit_spread": b.credit_spread,
                        "liquidity_indicator": b.liquidity_indicator,
                        "liquidity_score": b.liquidity_score,
                        "num_historical_trades": 2,
                    }
                )
                pct = out.point_pct
                est_vals.append(out.point_pct * b.face_value / 100.0)
                if pct < 90.0:
                    dist_bins["< 90%"] += 1
                elif pct < 95.0:
                    dist_bins["90-95%"] += 1
                elif pct < 100.0:
                    dist_bins["95-100%"] += 1
                elif pct < 105.0:
                    dist_bins["100-105%"] += 1
                else:
                    dist_bins["> 105%"] += 1
            except Exception:
                continue
        if est_vals and avg_val == 0.0:
            avg_val = float(np.mean(est_vals))

    metrics_json = predictor.get_metrics() if predictor.is_ready() else {}
    best_test = metrics_json.get("best_model_test_metrics", {})
    cal_overall = metrics_json.get("calibration_diagnostics", {}).get("overall", {})

    latest_list = [
        {
            "valuation_id": r.valuation_id,
            "bond_id": r.bond_id,
            "issuer_name": r.issuer_name,
            "valuation_date": r.valuation_date.isoformat(),
            "face_value": r.face_value,
            "estimated_fair_value": r.estimated_fair_value,
            "interval_95_lower": r.interval_95_lower,
            "interval_95_upper": r.interval_95_upper,
            "calibration_status": r.calibration_status,
            "ood_flag": r.ood_flag,
        }
        for r in recent_recs
    ]

    return OverviewSummaryResponse(
        total_bonds_in_catalog=total_bonds,
        synthetic_bonds_in_catalog=synthetic_bonds,
        total_valuations_run=int(total_vals),
        average_estimated_value=round(float(avg_val), 2),
        high_uncertainty_bonds=high_uncertainty_count,
        average_model_mae_pct=float(best_test.get("mae", 0.0)),
        average_model_rmse_pct=float(best_test.get("rmse", 0.0)),
        selected_model=str(metrics_json.get("selected_model", "Not Trained")),
        empirical_coverage_90=float(cal_overall.get("empirical_coverage_90", 0.0)),
        empirical_coverage_95=float(cal_overall.get("empirical_coverage_95", 0.0)),
        latest_valuations=latest_list,
        valuation_distribution=[{"bucket": k, "count": v} for k, v in dist_bins.items()],
        liquidity_breakdown=liquidity_breakdown,
    )
