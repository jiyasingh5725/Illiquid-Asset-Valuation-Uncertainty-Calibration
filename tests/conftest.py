"""Pytest fixtures for isolated database and API integration testing."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from src.config import ROOT_DIR
from src.database.session import Base, create_db_engine
from src.main import create_app
from src.ml.predictor import BondValuationPredictor
from src.services.bond_service import seed_synthetic_bonds_if_empty
from src.train import run_training_pipeline


@pytest.fixture(scope="session")
def trained_models_dir() -> Path:
    models_dir = ROOT_DIR / "models"
    if not (models_dir / "bondiq_bundle.joblib").exists():
        run_training_pipeline(
            n_bonds=160,
            seed=42,
            data_path=ROOT_DIR / "data" / "synthetic_bonds.csv",
            models_dir=models_dir,
        )
    return models_dir


@pytest.fixture()
def api_client(tmp_path: Path, trained_models_dir: Path):
    """Create a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_bondiq.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    # Seed synthetic catalog into isolated test DB
    db = TestingSessionLocal()
    try:
        seed_synthetic_bonds_if_empty(db, data_path=ROOT_DIR / "data" / "synthetic_bonds.csv", seed=42)
    finally:
        db.close()

    from src.api.deps import get_db, get_predictor_dep

    app = create_app()
    predictor = BondValuationPredictor(models_dir=trained_models_dir)

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_predictor_dep] = lambda: predictor

    with TestClient(app) as client:
        yield client
    test_engine.dispose()
