"""Integration tests for FastAPI endpoints, CSV validation, and portfolio covariance."""

from __future__ import annotations


def test_health_and_model_endpoints(api_client):
    resp = api_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["model_ready"] is True
    assert data["total_bonds_in_db"] >= 100

    perf = api_client.get("/api/models/performance")
    assert perf.status_code == 200
    assert "calibration_diagnostics" in perf.json()

    comp = api_client.get("/api/models/comparison")
    assert comp.status_code == 200
    assert len(comp.json()["comparison"]) >= 5

    ov = api_client.get("/api/overview")
    assert ov.status_code == 200
    assert ov.json()["total_bonds_in_catalog"] >= 100

    bonds_list = api_client.get("/api/bonds?limit=500")
    assert bonds_list.status_code == 200
    bl_json = bonds_list.json()
    assert bl_json["total"] >= 100
    assert len(bl_json["bonds"]) >= 100

    bond_001 = api_client.get("/api/bonds/BOND-001")
    assert bond_001.status_code == 200
    assert len(bond_001.json()["transactions"]) >= 1


def test_bond_crud_lifecycle(api_client):
    payload = {
        "bond_id": "UNIT-TEST-01",
        "issuer_name": "Unit Test Corp",
        "bond_type": "Corporate",
        "face_value": 10000.0,
        "coupon_rate": 0.082,
        "coupon_frequency": "Semiannual",
        "day_count": "Actual/Actual",
        "issue_date": "2024-01-15",
        "maturity_date": "2030-01-15",
        "credit_rating": "A+",
        "currency": "INR",
        "market_reference_rate": 0.068,
        "liquidity_indicator": "Low",
    }
    created = api_client.post("/api/bonds", json=payload)
    assert created.status_code == 201
    assert created.json()["bond_id"] == "UNIT-TEST-01"

    fetched = api_client.get("/api/bonds/UNIT-TEST-01")
    assert fetched.status_code == 200
    assert fetched.json()["issuer_name"] == "Unit Test Corp"

    updated = api_client.put("/api/bonds/UNIT-TEST-01", json={"credit_rating": "AA-"})
    assert updated.status_code == 200
    assert updated.json()["credit_rating"] == "AA-"

    deleted = api_client.delete("/api/bonds/UNIT-TEST-01")
    assert deleted.status_code == 200

    missing = api_client.get("/api/bonds/UNIT-TEST-01")
    assert missing.status_code == 404


def test_csv_upload_validation(api_client):
    csv_content = (
        "bond_id,issuer_name,face_value,coupon_rate,issue_date,maturity_date,credit_rating,liquidity_indicator\n"
        "CSV-OK-1,Valid Issuer,10000,0.078,2024-01-01,2029-01-01,AA,Medium\n"
        "CSV-BAD-1,Bad Dates Issuer,10000,0.08,2030-01-01,2025-01-01,BBB,Low\n"
    )
    resp = api_client.post(
        "/api/bonds/upload",
        files={"file": ("bonds.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["uploaded_count"] == 1
    assert body["rejected_count"] == 1
    assert len(body["errors"]) == 1

    # Non-csv extension rejected
    bad_ext = api_client.post(
        "/api/bonds/upload",
        files={"file": ("bonds.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400


def test_valuation_calculate_retrieve_and_batch_portfolio(api_client):
    calc = api_client.post("/api/valuation/calculate", json={"bond_id": "BOND-001"})
    assert calc.status_code == 200
    rep = calc.json()
    assert rep["bond_info"]["bond_id"] == "BOND-001"
    assert rep["interval_95_lower"] <= rep["interval_90_lower"] <= rep["estimated_fair_value"]
    assert rep["estimated_fair_value"] <= rep["interval_90_upper"] <= rep["interval_95_upper"]
    assert len(rep["model_explanation"]["influential_factors"]) >= 3

    fetched = api_client.get(f"/api/valuation/{rep['valuation_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["valuation_id"] == rep["valuation_id"]

    # Batch portfolio covariance invariant
    batch = api_client.post(
        "/api/valuation/batch",
        json={"bond_ids": ["BOND-001", "BOND-002", "BOND-003", "BOND-004"]},
    )
    assert batch.status_code == 200
    ps = batch.json()["portfolio_summary"]
    assert ps["total_bonds"] == 4
    assert (
        ps["naive_independent_95_width"]
        <= ps["correlation_adjusted_95_width"]
        <= ps["fully_correlated_95_width"]
    )
