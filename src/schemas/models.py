"""Pydantic schemas for ML model performance, comparison, and health endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    model_ready: bool
    selected_model: str | None
    database_connected: bool
    total_bonds_in_db: int
    total_valuations_in_db: int


class OverviewSummaryResponse(BaseModel):
    total_bonds_in_catalog: int
    synthetic_bonds_in_catalog: int
    total_valuations_run: int
    average_estimated_value: float
    high_uncertainty_bonds: int
    average_model_mae_pct: float
    average_model_rmse_pct: float
    selected_model: str
    empirical_coverage_90: float
    empirical_coverage_95: float
    latest_valuations: list[dict[str, Any]]
    valuation_distribution: list[dict[str, Any]]
    liquidity_breakdown: list[dict[str, Any]]
