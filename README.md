# BondIQ — Illiquid Fixed-Income Valuation & Uncertainty Calibration Engine

**Candidate Name:** Jiya Singh.

**College Roll Number:** 23BCE10406.

**Selected Problem Statement Identifier & Title:** Problem 2: Illiquid Asset Valuation & Uncertainty Calibration.

BondIQ is an end-to-end fixed-income valuation, uncertainty quantification, and analytics platform designed for **non-actively traded (illiquid) bonds**. Rather than outputting an overconfident point price, BondIQ pairs deterministic discounted cash-flow (DCF) financial mathematics with machine-learning fair-value estimation, **finite-sample split conformal prediction intervals**, quantile regression diagnostics, out-of-distribution (OOD) detection, SHAP-based explainability, and covariance-aware portfolio aggregation.

> **Synthetic Data Disclosure:** The bundled dataset ([data/synthetic_bonds.csv](data/synthetic_bonds.csv)) and panel training set are **simulated synthetic data** (`is_synthetic=True`, `data_source="synthetic_simulated"`). They are intended solely for pipeline validation and uncertainty calibration demonstration, not as real market transactions.

---

## 1. Repository Architecture

```text
.
├── README.md                    # System documentation, setup, API & execution guide
├── SUBMISSION.md                # Technical quantitative engineering write-up
├── Dockerfile                   # Multi-stage production container (React build + FastAPI)
├── requirements.txt             # Pinned Python 3.12 dependencies
├── pytest.ini                   # Pytest configuration
├── .env.example                 # Environment variable template
├── data/
│   ├── README.md                # Synthetic data assumptions & schema documentation
│   ├── synthetic_bonds.csv      # 160 simulated fixed-income instruments
│   └── synthetic_panel.csv      # 1,183 multi-date panel observations
├── models/
│   ├── bondiq_bundle.joblib     # Serialized feature engineer, ML model, quantile suite, conformal calibrator & OOD detector
│   └── model_metrics.json       # Held-out test metrics, model comparison & calibration diagnostics
├── src/
│   ├── main.py                  # FastAPI entrypoint, lifespan initialization, static bundle mount
│   ├── config.py                # Pydantic settings (SQLite default, PostgreSQL ready)
│   ├── train.py                 # Reproducible training, calibration & artifact export CLI
│   ├── api/                     # REST endpoints (bonds CRUD/CSV, valuation, batch, models, health)
│   ├── pricing/                 # Deterministic DCF engine, schedules, day-count conventions, YTM solver, QuantLib check
│   ├── data_gen/                # Reproducible synthetic bond & sparse-trade generator
│   ├── ml/                      # Leak-free feature engineering, GroupKFold model selection & inference
│   ├── uncertainty/             # Normalized Split Conformal Prediction, Quantile Regression, OOD & calibration metrics
│   ├── explainability/          # SHAP / perturbation attributions, comparable bonds, sensitivities & narrative
│   ├── analytics/               # Factor-covariance portfolio uncertainty aggregation
│   ├── database/                # SQLAlchemy ORM models & session management
│   ├── schemas/                 # Pydantic request/response contracts
│   ├── services/                # Business orchestration layer
│   └── frontend/                # React + Vite + Tailwind CSS + Recharts interactive dashboard
└── tests/
    ├── conftest.py              # Isolated DB & TestClient fixtures
    ├── test_pricing.py          # Financial math unit, edge-case & invariant tests
    ├── test_ml_uncertainty.py   # Conformal, quantile regression, split & OOD tests
    └── test_api.py              # End-to-end API, CSV validation & portfolio covariance tests
```

---

## 2. Execution Flow (Input to Calibrated Valuation)

1. **Bond Ingestion (`src/services/bond_service.py`)**: Bonds are entered manually, uploaded via CSV, or loaded from the seeded synthetic catalog in SQLite (PostgreSQL-compatible via `BONDIQ_DATABASE_URL`).
2. **Deterministic Financial Baseline (`src/pricing/`)**: Generates backward coupon schedules, computes day-count year fractions (`Actual/Actual`, `30/360`, `Actual/365`), accrued interest, clean/dirty prices, Macaulay/modified duration, DV01, and optional QuantLib cross-checks. Missing discount rates are never silently fabricated.
3. **Leak-Free Feature Engineering (`src/ml/features.py`)**: Computes observable domain anchors (`dcf_proxy_pct`, `coupon_duration_proxy`, `staleness_x_duration`, training-only peer averages) without peeking at calibration or test targets.
4. **ML Point Estimation (`src/ml/trainer.py`, `src/ml/predictor.py`)**: Compares Baseline Median, Linear Regression (Ridge), Random Forest, Gradient Boosting, and XGBoost via instrument-grouped `GroupKFold` cross-validation on time-withheld splits.
5. **Uncertainty Calibration (`src/uncertainty/`)**:
   - **Normalized Split Conformal Prediction** computes finite-sample quantiles $q_{0.90}, q_{0.95}$ on a strictly separate calibration set using local spread scaling from a training-fitted Quantile Regression suite.
   - **OOD & Data Sufficiency Detector** flags extreme features, unknown ratings, stale trades, and sparse peer density via Mahalanobis distance and training bounds.
6. **Explainability & Reporting (`src/explainability/explainer.py`)**: Generates SHAP attributions, comparable bond lookups, rate/spread/liquidity sensitivity tables, and a structured **BONDIQ – VALUATION REPORT (Sections A–G)**.

---

## 3. Technology Stack

- **Backend & API**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Uvicorn
- **Financial Mathematics**: Custom deterministic cash-flow & schedule engine, SciPy (`brentq`), QuantLib-Python cross-verification
- **Machine Learning & Uncertainty**: Scikit-learn, XGBoost, NumPy, Pandas, SciPy, SHAP, custom finite-sample Normalized Split Conformal & Quantile Regression
- **Database**: SQLite (default local persistence), PostgreSQL-compatible via `BONDIQ_DATABASE_URL`
- **Frontend**: React 18, Vite 6, Tailwind CSS, Recharts, Lucide React

---

## 4. Local Setup & Execution

### Prerequisites
- Python 3.11+ (tested on Python 3.12.6)
- Node.js 20+ & npm

### 1) Install Backend Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2) Configure Environment (Optional)
Copy `.env.example` to `.env` if you want to customize database URL, ports, or paths:
```powershell
Copy-Item .env.example .env
```

### 3) Generate Synthetic Data & Train/Calibrate Models
```powershell
.\.venv\Scripts\python.exe -m src.train --n-bonds 160 --seed 42
```
This exports `data/synthetic_bonds.csv`, `data/synthetic_panel.csv`, `models/bondiq_bundle.joblib`, and `models/model_metrics.json`.

### 4) Start Backend API
```powershell
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
```
Open interactive Swagger/OpenAPI docs at `http://127.0.0.1:8000/docs`.

### 5) Install & Start Frontend Dashboard
```powershell
cd src/frontend
npm.cmd install
npm.cmd run dev
```
Open the dashboard at `http://localhost:5173`. (Alternatively, run `npm.cmd run build` in `src/frontend` and FastAPI serves the built SPA directly on `http://127.0.0.1:8000/`.)

---

## 5. Docker Build & Run

```bash
docker build -t bondiq:latest .
docker run --rm -p 8000:8000 --name bondiq-app bondiq:latest
```
Once running, both the API (`http://localhost:8000/docs`) and the compiled React dashboard (`http://localhost:8000/`) are served from the container as non-root user `bondiq`.

---

## 6. Running Automated Tests

Execute the complete unit, invariant, edge-case, and API integration test suite with one command:
```powershell
.\.venv\Scripts\python.exe -m pytest
```

---

## 7. API Endpoints & Example Requests

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service, database, and model readiness check |
| `GET` | `/api/overview` | Dashboard KPIs, valuation distribution, recent activity |
| `POST` | `/api/bonds` | Create a new bond record |
| `GET` | `/api/bonds` | Search and filter bond catalog |
| `GET` | `/api/bonds/{bond_id}` | Fetch bond details and trade history |
| `PUT` | `/api/bonds/{bond_id}` | Update an existing bond |
| `DELETE` | `/api/bonds/{bond_id}` | Delete a bond record |
| `POST` | `/api/bonds/upload` | Bulk CSV upload with row-level validation |
| `POST` | `/api/valuation/calculate` | Generate Sections A–G valuation & uncertainty report |
| `POST` | `/api/valuation/batch` | Portfolio valuation with covariance-adjusted uncertainty |
| `GET` | `/api/valuation/{valuation_id}` | Retrieve saved valuation report |
| `GET` | `/api/models/performance` | Full test metrics, scatter, residuals & calibration curves |
| `GET` | `/api/models/comparison` | Candidate model CV/test comparison & quantile metrics |

**Example Valuation Request:**
```bash
curl -X POST http://127.0.0.1:8000/api/valuation/calculate \
  -H "Content-Type: application/json" \
  -d '{"bond_id": "BOND-001"}'
```

---

## 8. Known Limitations

1. **Synthetic Training Data:** Real OTC corporate bond quotes (e.g., TRACE, FIMMDA, Bloomberg BVAL) are not bundled; model accuracy and calibration reflect simulated market dynamics until retrained on institutional trade feeds.
2. **Exchangeability Assumption:** Split conformal coverage guarantees rely on approximate exchangeability between calibration and test observations; severe macro regime breaks or OOD instruments (flagged by `ood_flag=true`) can degrade empirical coverage.
3. **Portfolio Covariance Approximation:** Portfolio-level uncertainty models cross-bond error correlation using a parametric factor structure (duration proximity, sector, rating tier, issuer overlap) rather than empirically estimated multi-bond residual covariance matrices.
4. **Fixed-Rate Bullet Scope:** Current deterministic cash-flow pricing covers fixed-rate and zero-coupon bullet structures; callable/putable embedded options and floating-rate resets are out of scope.
