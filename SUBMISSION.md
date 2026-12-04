# SUBMISSION — BondIQ: Illiquid Fixed-Income Valuation & Uncertainty Calibration Engine

## 1. Problem Definition

Valuing illiquid fixed-income securities—such as thinly traded corporate, infrastructure, and municipal bonds—is fundamentally an inference-under-sparsity problem. Unlike listed equities with continuous limit order books, many OTC debt instruments trade only sporadically (weeks or months apart). When an institution marks its portfolio to fair value:

- **Last traded prices are stale** and reflect superseded interest-rate and credit-spread regimes.
- **Observed yields to maturity (YTM) and credit spreads are frequently missing** for illiquid issues.
- **Point estimates alone conceal risk**: a ₹9,720 estimate on a liquid AAA sovereign bond carries far less valuation risk than the exact same point estimate on an illiquid BB+ corporate bond last traded 200 days ago.

BondIQ addresses this by delivering **statistically calibrated prediction intervals**, **deterministic financial cash-flow baselines**, **out-of-distribution (OOD) diagnostics**, and **transparent attribution** alongside every fair-value estimate.

---

## 2. Why Illiquid Fixed-Income Instruments Are Difficult to Value

1. **Regime Drift During Non-Trading Windows:** Even if a bond traded cleanly 180 days ago, shifts in the risk-free curve ($\Delta r_f$) and sector credit spreads ($\Delta s$) move fair value proportionally to modified duration ($\Delta P / P \approx -D_{\text{mod}} \Delta y$).
2. **Heteroscedastic Microstructure Noise:** Bid-ask bounce, dealer inventory constraints, and asymmetric information cause true price dispersion to scale with illiquidity and duration.
3. **Missing Benchmark Inputs:** Deterministic discounted cash-flow (DCF) formulas require an exact discount yield or spot curve. When those inputs are unobserved, naive imputation silently introduces unquantified bias.
4. **Cross-Asset Correlation at Portfolio Level:** Treating bond-level valuation errors as statistically independent ($\sqrt{\sum \sigma_i^2}$) dramatically understates portfolio uncertainty because bonds share common rate, sector, and credit-tier factors.

---

## 3. Proposed Solution & System Architecture

BondIQ separates responsibilities across clean, decoupled modules inside `src/`:

- **Deterministic Financial Pricing Engine (`src/pricing/`)**: Pure Python + SciPy (`brentq`) cash-flow schedule generator, day-count calculator (`Actual/Actual`, `30/360`, `Actual/365`), accrued interest calculator, YTM/spot-curve discounter, and optional QuantLib-Python verification.
- **Synthetic Data Generator (`src/data_gen/`)**: Produces 160 clearly tagged synthetic instruments (`BOND-001` through `BOND-160`) and a 1,183-row multi-date panel (`2024`–`2026`) simulating rate regime shifts, stale trades, missing YTMs/spreads, and heteroscedastic microstructure noise.
- **ML Valuation Engine (`src/ml/`)**: Leak-free feature engineering (`BondFeatureEngineer`) and scikit-learn preprocessing pipeline evaluated with instrument-grouped `GroupKFold` cross-validation on time-withheld splits across five estimators.
- **Uncertainty Calibration Engine (`src/uncertainty/`)**:
  - **Normalized Split Conformal Prediction (`SplitConformalCalibrator`)** for 90% and 95% finite-sample intervals.
  - **Quantile Regression Suite (`QuantileRegressionSuite`)** estimating ordered quantiles ($0.025, 0.05, 0.50, 0.95, 0.975$).
  - **Out-of-Distribution & Data Sufficiency Detector (`OODDetector`)** combining regularized Mahalanobis distance, training range checks, and peer/trade sparsity rules.
- **Explainability & Portfolio Analytics (`src/explainability/`, `src/analytics/`)**: SHAP / perturbation feature attributions, comparable bond retrieval, counterfactual rate/spread/liquidity sensitivity tables, and factor-covariance portfolio uncertainty aggregation.
- **API, Persistence & Dashboard (`src/api/`, `src/database/`, `src/frontend/`)**: FastAPI REST service, SQLite/PostgreSQL SQLAlchemy persistence, and a 5-page React + Vite + Tailwind + Recharts analytics terminal.

---

## 4. Financial Pricing Methodology & Mathematical Formulation

Given valuation date $t_0$, issue date $t_{\text{issue}}$, maturity date $t_{\text{mat}}$, face value $F$, annual coupon rate $c$, payment frequency $m \in \{0, 1, 2, 4\}$, and day-count convention $\mathcal{D} \in \{\text{Actual/Actual}, \text{30/360}, \text{Actual/365}\}$:

1. **Cash-Flow Schedule:** Generated backward from $t_{\text{mat}}$ to $t_{\text{issue}}$ in steps of $12/m$ months. For each future payment date $t_k > t_0$, cash flow is $CF_k = F \frac{c}{m} + F \cdot \mathbf{1}_{t_k = t_{\text{mat}}}$ (or $CF_1 = F$ for zero-coupon bonds).
2. **Discount Factor & Dirty Price:** Using periodic compounding at frequency $m$ ($m=2$ for zero-coupon) and year fraction $\tau_k = \text{year\_fraction}_{\mathcal{D}}(t_0, t_k)$:
   $$DF(t_k) = \left(1 + \frac{r(t_k)}{m}\right)^{-m \tau_k}, \qquad P_{\text{dirty}} = \sum_{t_k > t_0} CF_k \cdot DF(t_k)$$
   where $r(t_k)$ is either the explicit YTM, `market_reference_rate + credit_spread`, or piecewise-linearly interpolated from `spot_curve` plus `credit_spread`.
3. **Accrued Interest & Clean Price:** With surrounding coupon dates $t_{\text{prev}} \le t_0 < t_{\text{next}}$:
   $$AI = F \cdot \frac{c}{m} \cdot \text{period\_fraction}_{\mathcal{D}}(t_{\text{prev}}, t_0, t_{\text{next}}), \qquad P_{\text{clean}} = P_{\text{dirty}} - AI$$
4. **Sensitivities:** Macaulay duration $D_{\text{Mac}} = \frac{1}{P_{\text{dirty}}} \sum \tau_k \cdot PV_k$, modified duration $D_{\text{Mod}} = \frac{D_{\text{Mac}}}{1 + r / m}$, and $\text{DV01} = P_{\text{dirty}} \cdot D_{\text{Mod}} \cdot 10^{-4}$.

---

## 5. Data Sources, Assumptions & Preprocessing

- **Dataset:** 160 distinct synthetic bonds (`data/synthetic_bonds.csv`) across 8 quarterly dates yielding **1,183 panel rows** (`data/synthetic_panel.csv`).
- **Avoiding Target Leakage:**
  - True fair price (`true_fair_price_pct`) is computed from latent unobserved yields + liquidity premia + heteroscedastic noise, and is **never** exposed as an input feature.
  - Observed `yield_to_maturity` is omitted in ~65% of Low/Illiquid observations and ~30% of Medium observations; `last_traded_price` reflects stale historical rate regimes (15–520 days prior).
  - Peer-group price statistics (`comparable_peer_price_pct`, `rating_spread_priors_`) are fitted **exclusively on the training split** inside `BondFeatureEngineer.fit()`.
- **Preprocessing (`build_preprocessor`)**: Median imputation + `StandardScaler` for 27 engineered numeric features (including missingness indicators `has_ytm`, `has_credit_spread`, `has_last_trade`) and most-frequent imputation + `OneHotEncoder(handle_unknown="ignore")` for categorical attributes (`bond_type`, `day_count`, `liquidity_indicator`).

---

## 6. ML Model Selection & Training Methodology

- **Time-Aware & Instrument-Aware Partitioning (`split_time_and_instrument_aware`)**:
  - Bonds are partitioned by `bond_id` with **zero instrument overlap**: 96 training bonds (**622 rows**, excluding the final valuation date `2026-12-04`), 32 calibration bonds (**223 rows**), and 32 held-out test bonds (**242 rows**, including `2026-12-04`).
- **Model Selection:** Candidates are compared via 5-fold `GroupKFold` (grouped by `bond_id`) on the training split only; the lowest CV-RMSE estimator is selected without peeking at calibration or test data.
- **Candidates Evaluated:** Training Median Baseline, Ridge-regularized Linear Regression, Random Forest, Gradient Boosting, XGBoost, and a non-ML Observable DCF Anchor baseline.

---

## 7. Uncertainty Quantification & Calibration Methodology

### A. Normalized Split Conformal Prediction (Primary Method)
Standard split conformal yields constant-width intervals, ignoring that illiquid long-duration bonds are inherently noisier than liquid short bonds. We compute locally adaptive difficulty scales $\hat{\sigma}(x) = \max\left(\frac{\hat{q}_{0.95}(x) - \hat{q}_{0.05}(x)}{3.29},\; 0.25\right)$ from a training-fitted quantile suite (independent of calibration/test targets). On the held-out calibration set ($n_{\text{cal}} = 223$), normalized nonconformity scores are:
$$s_i = \frac{|y_i - \hat{y}_i|}{\hat{\sigma}(x_i)}$$
For miscoverage $\alpha \in \{0.10, 0.05\}$, the finite-sample conformal quantile $q_{1-\alpha}$ is the $k = \lceil (n_{\text{cal}} + 1)(1 - \alpha) \rceil$-th order statistic of $\{s_i\}$. New prediction intervals are:
$$\hat{I}_{1-\alpha}(x_*) = \left[\max\left(0,\; \hat{y}(x_*) - q_{1-\alpha}\hat{\sigma}(x_*)\right),\; \hat{y}(x_*) + q_{1-\alpha}\hat{\sigma}(x_*)\right]$$
If $k > n_{\text{cal}}$ or $n_{\text{cal}} < 30$, `SplitConformalCalibrator` explicitly flags `UNRELIABLE_INSUFFICIENT_CALIBRATION`.

### B. Quantile Regression & OOD Detection
- **Quantile Regression (`QuantileRegressionSuite`)**: Fits five `GradientBoostingRegressor(loss="quantile")` models at $\tau \in \{0.025, 0.05, 0.50, 0.95, 0.975\}$, enforces non-crossing via row-wise sorting, and evaluates pinball loss.
- **OOD Detection (`OODDetector`)**: Computes regularized Mahalanobis distance across 7 core financial/liquidity features against the 99th training percentile (`4.076`), plus univariate bound checks and unknown-rating flags.

### C. Portfolio Covariance Uncertainty (`src/analytics/portfolio.py`)
Portfolio 95% half-width aggregates bond position half-widths $h_i = w_i \cdot \frac{U_{95,i} - L_{95,i}}{2}$ via $\sqrt{h^\top R h}$, where $R_{ij} \in [0.10, 0.90]$ models shared exposure to duration proximity, sector/bond type, credit rating tier, and issuer concentration. Both the naive independent bound and comonotonic upper bound are reported alongside the correlation-adjusted interval.

---

## 8. Experimental Results (Actual Measured Metrics)

All metrics below are taken directly from `models/model_metrics.json` (seed `42`, synthetic panel `n = 1,183`, held-out test set `n_test = 242` across 32 unseen bonds):

### Point Prediction Model Comparison (% of Face Value)

| Model | CV MAE | CV RMSE | Test MAE | Test RMSE | Test R² | Test MAPE | Selected |
|---|---:|---:|---:|---:|---:|---:|:---:|
| Baseline (Training Median) | 8.5558 | 12.6334 | 6.2140 | 7.6980 | -0.0216 | 7.05% | No |
| Observable DCF Anchor (No ML) | — | — | 1.6813 | 2.5106 | 0.8913 | 1.90% | No |
| **Linear Regression (Ridge)** | **1.5625** | **2.1726** | **1.5143** | **2.0949** | **0.9243** | **1.72%** | **Yes** |
| Gradient Boosting | 1.5797 | 2.2876 | 1.6461 | 2.4416 | 0.8972 | 1.86% | No |
| Random Forest | 1.7082 | 2.3584 | 1.6932 | 2.5487 | 0.8880 | 1.92% | No |
| XGBoost | 1.6279 | 2.2906 | 1.6932 | 2.6299 | 0.8808 | 1.93% | No |

Out-of-time subset on `2026-12-04` (`n = 32` unseen bonds): MAE = **1.4807**, RMSE = **1.7969**, R² = **0.9428**.

### Uncertainty Calibration Results (`n_cal = 223`, `n_test = 242`)

| Method | 90% Empirical Coverage | 95% Empirical Coverage | Mean 90% Width | Mean 95% Width |
|---|---:|---:|---:|---:|
| **Normalized Split Conformal** | **90.91%** | **93.80%** | **6.86%** | **8.88%** |
| Unnormalized Split Conformal | 84.71% | 91.32% | 5.54% | 6.79% |
| Raw Quantile Regression | 78.93% | 88.43% | 6.29% | 11.79% |

**Adaptive Widths by Liquidity Tier (Normalized Split Conformal):**
- **High Liquidity (`n=23`)**: 95% coverage = **95.65%**, mean 95% width = **6.78%**
- **Medium Liquidity (`n=93`)**: 95% coverage = **95.70%**, mean 95% width = **8.79%**
- **Low Liquidity (`n=88`)**: 95% coverage = **93.18%**, mean 95% width = **9.20%**
- **Illiquid (`n=38`)**: 95% coverage = **89.47%**, mean 95% width = **9.64%**

Quantile Regression mean pinball loss across the 5 quantile levels: **0.3912**.

---

## 9. Engineering Decisions & Trade-Offs

1. **Normalized Split Conformal over Raw Quantile Regression:** Raw quantile regression under-covered out-of-sample (88.43% vs 95% target), whereas calibrating quantile-derived local scales with finite-sample split conformal achieved 93.80% empirical coverage while preserving adaptive widths across liquidity tiers.
2. **Feature-Engineered Linear Model vs Tree Ensembles:** Because bond prices vary smoothly and nearly linearly with duration-weighted yield differences (`dcf_proxy_pct`, `coupon_duration_proxy`), Ridge-regularized linear regression generalized best across unseen instruments and rate regimes (Test RMSE 2.09 vs 2.44–2.63 for tree ensembles), avoiding step-function extrapolation limits.
3. **Explicit Rate Integrity over Silent Imputation:** Deterministic DCF pricing raises `MissingMarketRateError` (and omits `theoretical_clean_price` with an explicit assumption note) when no rate/curve is provided, rather than fabricating hidden market yields.

---

## 10. Limitations, Risks & Future Improvements

- **Synthetic Data Scope:** Validated on simulated data; production deployment requires retraining and recalibrating on historical OTC transaction tapes (e.g., TRACE / FIMMDA) and live yield-curve feeds.
- **Conditional Coverage in Extreme Tails:** While marginal 90%/95% coverage is well calibrated, the `Illiquid` subgroup (`n=38`) exhibits slightly lower coverage (89.47% at 95% nominal); group-conditional (Mondrian) conformal calibration by liquidity tier is a natural next enhancement.
- **Instrument Coverage:** Expanding the deterministic engine to handle callable/putable bonds (OAS/lattice pricing), amortizing schedules, and floating-rate notes.
- **Docker Verification Note:** A multi-stage `Dockerfile` is provided and reviewed, though local `docker build` could not be executed in this environment because the Docker CLI/daemon is not installed locally.
