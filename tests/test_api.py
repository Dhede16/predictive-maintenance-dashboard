"""End-to-end API tests against the live FastAPI app and XAMPP MySQL database."""

from __future__ import annotations

import io
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.db import get_conn
from backend.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _cleanup(pred_ids: list[int], batch_ids: list[int]) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            for pid in pred_ids:
                cur.execute("DELETE FROM predictions WHERE id = %s", (pid,))
            for bid in batch_ids:
                cur.execute("DELETE FROM predictions WHERE batch_id = %s", (bid,))
                cur.execute("DELETE FROM prediction_batches WHERE id = %s", (bid,))


def test_health_and_model_info(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["model_name"] in {"random_forest", "xgboost", "lightgbm"}
    assert 0 < body["thresholds"]["T_medium"] < body["thresholds"]["T_high"] < 1

    info = client.get("/api/model-info")
    assert info.status_code == 200
    data = info.json()
    assert set(data["models"].keys()) == {"random_forest", "xgboost", "lightgbm"}
    assert len(data["feature_importance"]) == 6


def test_predict_single_and_out_of_range_and_cleanup(client: TestClient):
    # Normal-looking sensor values
    r1 = client.post(
        "/api/predict",
        json={
            "product_id": "TEST-NORMAL-01",
            "type": "M",
            "air_temp_k": 298.5,
            "process_temp_k": 309.0,
            "rotational_speed_rpm": 1550,
            "torque_nm": 40.0,
            "tool_wear_min": 20,
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["risk_level"] in {"Rendah", "Sedang", "Tinggi"}
    assert 0.0 <= b1["risk_score"] <= 1.0
    assert b1["out_of_range_warnings"] == []

    # High-stress out-of-range values
    r2 = client.post(
        "/api/predict",
        json={
            "product_id": "TEST-STRESS-01",
            "type": "L",
            "air_temp_k": 310.0,
            "process_temp_k": 320.0,
            "rotational_speed_rpm": 1200,
            "torque_nm": 85.0,
            "tool_wear_min": 260,
        },
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert len(b2["out_of_range_warnings"]) >= 1

    # Invalid input rejected by Pydantic
    bad = client.post(
        "/api/predict",
        json={
            "type": "Z",
            "air_temp_k": -5,
            "process_temp_k": 309.0,
            "rotational_speed_rpm": 0,
            "torque_nm": 40.0,
            "tool_wear_min": -1,
        },
    )
    assert bad.status_code == 422

    # History search finds our inserted row
    hist = client.get("/api/predictions", params={"search": "TEST-NORMAL-01", "source": "manual"})
    assert hist.status_code == 200
    assert any(item["id"] == b1["id"] for item in hist.json()["items"])

    # Summary endpoint works
    summary = client.get("/api/dashboard/summary")
    assert summary.status_code == 200
    assert summary.json()["total_predictions"] >= 2

    _cleanup([b1["id"], b2["id"]], [])


def test_predict_batch_csv_bom_and_validation(client: TestClient):
    df = pd.DataFrame(
        [
            {
                "Product ID": "BATCH-01",
                "Type": "M",
                "Air temperature [K]": 299.1,
                "Process temperature [K]": 309.8,
                "Rotational speed [rpm]": 1500,
                "Torque [Nm]": 42.1,
                "Tool wear [min]": 50,
            },
            {
                "Product ID": "BATCH-02",
                "Type": "L",
                "Air temperature [K]": 303.2,
                "Process temperature [K]": 311.5,
                "Rotational speed [rpm]": 1300,
                "Torque [Nm]": 65.0,
                "Tool wear [min]": 220,
            },
        ]
    )
    csv_bytes = df.to_csv(index=False).encode("utf-8-sig")

    res = client.post(
        "/api/predict/batch",
        files={"file": ("test_bom.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_rows"] == 2
    assert body["normal_count"] + body["medium_count"] + body["high_count"] == 2
    assert len(body["preview"]) == 2

    # Missing required column must return 400
    bad_csv = b"Type,Torque [Nm]\nL,40.0\n"
    bad_res = client.post(
        "/api/predict/batch",
        files={"file": ("bad.csv", bad_csv, "text/csv")},
    )
    assert bad_res.status_code == 400

    # Excel upload works
    xlsx_buf = io.BytesIO()
    df.to_excel(xlsx_buf, index=False)
    xlsx_res = client.post(
        "/api/predict/batch",
        files={
            "file": (
                "test_upload.xlsx",
                xlsx_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_res.status_code == 200
    assert xlsx_res.json()["total_rows"] == 2

    _cleanup([], [body["batch_id"], xlsx_res.json()["batch_id"]])
