"""Application configuration and environment settings for BondIQ."""

from __future__ import annotations

import os
from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Central configuration loaded from environment variables or defaults."""

    env: str = "development"
    app_name: str = "BondIQ"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = f"sqlite:///{(ROOT_DIR / 'bondiq.db').as_posix()}"
    data_path: str = str(ROOT_DIR / "data" / "synthetic_bonds.csv")
    models_dir: str = str(ROOT_DIR / "models")
    random_seed: int = 42
    conformal_alphas: str = "0.10,0.05"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_prefix="BONDIQ_",
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def alpha_list(self) -> list[float]:
        return [float(a.strip()) for a in self.conformal_alphas.split(",") if a.strip()]

    @property
    def resolved_data_path(self) -> Path:
        p = Path(self.data_path)
        return p if p.is_absolute() else ROOT_DIR / p

    @property
    def resolved_models_dir(self) -> Path:
        p = Path(self.models_dir)
        return p if p.is_absolute() else ROOT_DIR / p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
