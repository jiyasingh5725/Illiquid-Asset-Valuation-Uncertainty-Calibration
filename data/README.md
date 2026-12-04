# BondIQ Synthetic Dataset Documentation

> **Important Disclosure:** Every row in `synthetic_bonds.csv` and `synthetic_panel.csv` is **simulated synthetic data** (`is_synthetic=True`, `data_source="synthetic_simulated"`). These files must never be presented as real market quotes or executed OTC trades.

## Files

- `synthetic_bonds.csv`: Current snapshot of **160 synthetic fixed-income instruments** (`BOND-001` through `BOND-160`) spanning Government, Corporate, Financial, Infrastructure, and Municipal issuers across credit ratings `AAA` to `B`, multiple coupon frequencies (`Annual`, `Semiannual`, `Quarterly`, `Zero`), and day-count conventions (`Actual/Actual`, `30/360`, `Actual/365`).
- `synthetic_panel.csv`: Multi-date longitudinal panel (**1,183 observations**) across 8 quarterly valuation dates used for time-aware and instrument-aware model training, split conformal calibration, and out-of-sample evaluation.

## Simulation Mechanics

1. **Latent Risk-Free & Spread Regimes:** Each valuation date applies an upward-sloping risk-free yield curve plus rating-tier and sector-specific credit spreads, an illiquidity yield premium proportional to `(1 - liquidity_score)`, and issuer-specific effects.
2. **Deterministic Reference Pricing:** Clean prices are computed via exact discounted cash-flow (`src/pricing/pricer.py`), then perturbed by heteroscedastic microstructure noise scaling with `(1 - liquidity_score)` and remaining maturity.
3. **Illiquid Observation Sparsity:**
   - Last traded prices come from earlier dates (up to 500+ days stale) under prior rate regimes.
   - Observed `yield_to_maturity` and `credit_spread` are frequently missing (`NaN`) for `Low` and `Illiquid` tiers.
   - All data can be regenerated deterministically via `python -m src.train --n-bonds 160 --seed 42`.
