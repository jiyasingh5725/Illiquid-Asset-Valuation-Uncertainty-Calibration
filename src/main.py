"""FastAPI application entrypoint for BondIQ."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api import bonds_router, models_router, valuation_router
from src.config import get_settings
from src.database.session import SessionLocal, init_db
from src.ml.predictor import get_predictor
from src.services.bond_service import seed_synthetic_bonds_if_empty
from src.train import run_training_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("bondiq")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    init_db()

    # Auto-train synthetic baseline artifacts if missing (e.g., fresh Docker container)
    predictor = get_predictor(settings.resolved_models_dir)
    if not predictor.is_ready():
        logger.info("Trained model artifacts not found; running initial synthetic training pipeline...")
        run_training_pipeline(
            n_bonds=160,
            seed=settings.random_seed,
            data_path=settings.resolved_data_path,
            models_dir=settings.resolved_models_dir,
        )
        predictor.load(force=True)
        predictor.get_metrics(force=True)

    db = SessionLocal()
    try:
        inserted = seed_synthetic_bonds_if_empty(
            db,
            data_path=settings.resolved_data_path,
            seed=settings.random_seed,
        )
        if inserted:
            logger.info("Seeded %d clearly-tagged synthetic bonds into database.", inserted)
    finally:
        db.close()

    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="BondIQ — Illiquid Fixed-Income Valuation & Uncertainty Calibration API",
        description=(
            "Deterministic bond pricing, ML fair-value estimation, finite-sample split conformal "
            "prediction intervals, quantile regression, OOD detection, and portfolio covariance analytics."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(bonds_router)
    app.include_router(valuation_router)
    app.include_router(models_router)

    # Serve built frontend bundle if present (e.g., in production Docker deployment)
    frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

    return app


app = create_app()
