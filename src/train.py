"""CLI entrypoint to generate synthetic datasets, train ML models, calibrate uncertainty, and export artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.config import get_settings
from src.data_gen.synthetic_generator import save_synthetic_datasets
from src.ml.trainer import train_and_evaluate


def run_training_pipeline(
    n_bonds: int = 160,
    seed: int = 42,
    data_path: Path | None = None,
    models_dir: Path | None = None,
) -> dict:
    settings = get_settings()
    catalog_path = data_path or settings.resolved_data_path
    panel_path = catalog_path.parent / "synthetic_panel.csv"
    out_models_dir = models_dir or settings.resolved_models_dir

    catalog_df, panel_df = save_synthetic_datasets(
        catalog_path=catalog_path,
        panel_path=panel_path,
        n_bonds=n_bonds,
        seed=seed,
    )
    metrics = train_and_evaluate(
        panel_df=panel_df,
        catalog_df=catalog_df,
        models_dir=out_models_dir,
        seed=seed,
    )
    return {
        "catalog_rows": len(catalog_df),
        "panel_rows": len(panel_df),
        "selected_model": metrics["selected_model"],
        "best_model_test_metrics": metrics["best_model_test_metrics"],
        "calibration_overall": metrics["calibration_diagnostics"]["overall"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train BondIQ valuation and uncertainty models.")
    parser.add_argument("--n-bonds", type=int, default=160, help="Number of synthetic bonds to generate.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
    args = parser.parse_args()

    summary = run_training_pipeline(n_bonds=args.n_bonds, seed=args.seed)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
