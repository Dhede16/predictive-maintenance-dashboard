"""FastAPI backend for AI4I 2020 Predictive Maintenance Dashboard."""

from __future__ import annotations

import io
import json
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

import joblib
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend.db import get_conn, init_db
from backend.schemas import BatchSummaryResponse, PredictRequest, PredictResponse

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
METRICS_PATH = MODELS_DIR / "metrics.json"

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_BATCH_ROWS = 10_000
ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

FEATURE_COLS = [
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]

FIELD_TO_COL = {
    "air_temp_k": "Air temperature [K]",
    "process_temp_k": "Process temperature [K]",
    "rotational_speed_rpm": "Rotational speed [rpm]",
    "torque_nm": "Torque [Nm]",
    "tool_wear_min": "Tool wear [min]",
}

# Loaded once at startup via lifespan.
state: dict = {
    "model": None,
    "metrics": None,
    "model_name": None,
    "t_medium": None,
    "t_high": None,
    "feature_ranges": {},
}


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not METRICS_PATH.exists():
        raise RuntimeError(
            f"Missing {METRICS_PATH}. Run `python ml/train.py` first."
        )
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    model_file = MODELS_DIR / metrics["best_model_file"]
    if not model_file.exists():
        raise RuntimeError(
            f"Missing model file {model_file}. Run `python ml/train.py` first."
        )

    state["metrics"] = metrics
    state["model"] = joblib.load(model_file)
    state["model_name"] = metrics["best_model"]
    state["t_medium"] = float(metrics["thresholds"]["T_medium"])
    state["t_high"] = float(metrics["thresholds"]["T_high"])
    state["feature_ranges"] = metrics["feature_ranges"]

    init_db()
    yield


app = FastAPI(
    title="AI4I 2020 Predictive Maintenance API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def classify_risk(risk_score: float) -> tuple[int, str, str, bool]:
    t_med = state["t_medium"]
    t_high = state["t_high"]
    if risk_score >= t_high:
        return 1, "Berpotensi Gagal", "Tinggi", True
    if risk_score >= t_med:
        return 0, "Normal", "Sedang", False
    return 0, "Normal", "Rendah", False


def check_out_of_range(row: dict) -> list[str]:
    warnings: list[str] = []
    ranges = state["feature_ranges"]
    for col, stats in ranges.items():
        val = row[col]
        if val < stats["min"] or val > stats["max"]:
            warnings.append(
                f"{col} ({val}) di luar rentang data training [{stats['min']} – {stats['max']}]"
            )
    return warnings


def serialize_dt(value) -> str:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    return str(value)


def parse_upload_dataframe(filename: str, content: bytes) -> pd.DataFrame:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Format file tidak didukung ({ext}). Gunakan .csv, .xlsx, atau .xls.",
        )

    try:
        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig")
        else:
            df = pd.read_excel(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Gagal membaca file {filename}: {exc}"
        ) from exc

    df.columns = [str(c).lstrip("\ufeff").strip() for c in df.columns]
    missing = [c for c in FEATURE_COLS if c not in df.columns]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Kolom wajib tidak ditemukan: {', '.join(missing)}",
        )
    if len(df) == 0:
        raise HTTPException(status_code=400, detail="File tidak berisi baris data.")
    if len(df) > MAX_BATCH_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"Jumlah baris ({len(df)}) melebihi batas maksimum {MAX_BATCH_ROWS} baris.",
        )

    # Validate Type and numeric columns strictly before running the model.
    df["Type"] = df["Type"].astype(str).str.strip().str.upper()
    invalid_types = set(df["Type"].unique()) - {"L", "M", "H"}
    if invalid_types:
        raise HTTPException(
            status_code=400,
            detail=f"Nilai kolom 'Type' tidak valid: {sorted(invalid_types)}. Hanya L, M, H yang diizinkan.",
        )

    for col in FIELD_TO_COL.values():
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            bad_rows = int(df[col].isna().sum())
            raise HTTPException(
                status_code=400,
                detail=f"Kolom '{col}' memiliki {bad_rows} nilai kosong atau bukan angka.",
            )

    if (df["Air temperature [K]"] <= 0).any() or (df["Process temperature [K]"] <= 0).any():
        raise HTTPException(status_code=400, detail="Suhu (Kelvin) harus lebih dari 0.")
    if (df["Rotational speed [rpm]"] <= 0).any():
        raise HTTPException(status_code=400, detail="Rotational speed [rpm] harus lebih dari 0.")
    if (df["Torque [Nm]"] <= 0).any():
        raise HTTPException(status_code=400, detail="Torque [Nm] harus lebih dari 0.")
    if (df["Tool wear [min]"] < 0).any():
        raise HTTPException(status_code=400, detail="Tool wear [min] tidak boleh negatif.")

    return df


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "model_name": state["model_name"],
        "thresholds": {
            "T_medium": state["t_medium"],
            "T_high": state["t_high"],
        },
    }


@app.get("/api/model-info")
def model_info():
    return state["metrics"]


@app.post("/api/predict", response_model=PredictResponse)
def predict_single(req: PredictRequest):
    row = {
        "Type": req.type,
        "Air temperature [K]": float(req.air_temp_k),
        "Process temperature [K]": float(req.process_temp_k),
        "Rotational speed [rpm]": int(req.rotational_speed_rpm),
        "Torque [Nm]": float(req.torque_nm),
        "Tool wear [min]": int(req.tool_wear_min),
    }
    X_in = pd.DataFrame([row], columns=FEATURE_COLS)
    risk_score = float(state["model"].predict_proba(X_in)[0, 1])
    risk_score = round(risk_score, 4)

    prediction, label, risk_level, alert = classify_risk(risk_score)
    warnings = check_out_of_range(row)
    model_name = state["model_name"]

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO predictions (
                    batch_id, product_id, type, air_temp_k, process_temp_k,
                    rotational_speed_rpm, torque_nm, tool_wear_min,
                    prediction, risk_score, risk_level, model_name
                ) VALUES (NULL, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    req.product_id,
                    req.type,
                    req.air_temp_k,
                    req.process_temp_k,
                    req.rotational_speed_rpm,
                    req.torque_nm,
                    req.tool_wear_min,
                    prediction,
                    risk_score,
                    risk_level,
                    model_name,
                ),
            )
            pred_id = cur.lastrowid
            cur.execute(
                "SELECT created_at FROM predictions WHERE id = %s", (pred_id,)
            )
            created_at = serialize_dt(cur.fetchone()["created_at"])

    return PredictResponse(
        id=pred_id,
        product_id=req.product_id,
        type=req.type,
        air_temp_k=req.air_temp_k,
        process_temp_k=req.process_temp_k,
        rotational_speed_rpm=req.rotational_speed_rpm,
        torque_nm=req.torque_nm,
        tool_wear_min=req.tool_wear_min,
        prediction=prediction,
        label=label,
        risk_score=risk_score,
        risk_level=risk_level,
        alert=alert,
        model_name=model_name,
        out_of_range_warnings=warnings,
        created_at=created_at,
    )


@app.post("/api/predict/batch", response_model=BatchSummaryResponse)
async def predict_batch(file: UploadFile = File(...)):
    filename = file.filename or "upload.csv"
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Ukuran file melebihi batas maksimum 5 MB.",
        )

    df = parse_upload_dataframe(filename, content)
    X_in = df[FEATURE_COLS].copy()
    probs = state["model"].predict_proba(X_in)[:, 1]
    model_name = state["model_name"]

    has_product_id = "Product ID" in df.columns
    rows_to_insert = []
    preview: list[dict] = []
    normal_count = 0
    medium_count = 0
    high_count = 0
    out_of_range_count = 0

    for idx, prob in enumerate(probs):
        src = df.iloc[idx]
        risk_score = round(float(prob), 4)
        prediction, label, risk_level, alert = classify_risk(risk_score)
        if risk_level == "Tinggi":
            high_count += 1
        elif risk_level == "Sedang":
            medium_count += 1
        else:
            normal_count += 1

        raw_pid = src["Product ID"] if has_product_id else None
        product_id = (
            str(raw_pid).strip()[:50]
            if raw_pid is not None and pd.notna(raw_pid) and str(raw_pid).strip()
            else None
        )

        row_dict = {
            "Type": str(src["Type"]),
            "Air temperature [K]": float(src["Air temperature [K]"]),
            "Process temperature [K]": float(src["Process temperature [K]"]),
            "Rotational speed [rpm]": int(round(float(src["Rotational speed [rpm]"]))),
            "Torque [Nm]": float(src["Torque [Nm]"]),
            "Tool wear [min]": int(round(float(src["Tool wear [min]"]))),
        }
        warnings = check_out_of_range(row_dict)
        if warnings:
            out_of_range_count += 1

        rows_to_insert.append(
            (
                product_id,
                row_dict["Type"],
                row_dict["Air temperature [K]"],
                row_dict["Process temperature [K]"],
                row_dict["Rotational speed [rpm]"],
                row_dict["Torque [Nm]"],
                row_dict["Tool wear [min]"],
                prediction,
                risk_score,
                risk_level,
                model_name,
            )
        )

        if len(preview) < 100:
            preview.append(
                {
                    "row": idx + 1,
                    "product_id": product_id,
                    "type": row_dict["Type"],
                    "air_temp_k": row_dict["Air temperature [K]"],
                    "process_temp_k": row_dict["Process temperature [K]"],
                    "rotational_speed_rpm": row_dict["Rotational speed [rpm]"],
                    "torque_nm": row_dict["Torque [Nm]"],
                    "tool_wear_min": row_dict["Tool wear [min]"],
                    "prediction": prediction,
                    "label": label,
                    "risk_score": risk_score,
                    "risk_level": risk_level,
                    "alert": alert,
                    "out_of_range": bool(warnings),
                }
            )

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO prediction_batches (filename, total_rows, failure_count)
                VALUES (%s, %s, %s)
                """,
                (filename[:255], len(rows_to_insert), high_count),
            )
            batch_id = cur.lastrowid
            cur.executemany(
                """
                INSERT INTO predictions (
                    batch_id, product_id, type, air_temp_k, process_temp_k,
                    rotational_speed_rpm, torque_nm, tool_wear_min,
                    prediction, risk_score, risk_level, model_name
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [(batch_id, *r) for r in rows_to_insert],
            )

    return BatchSummaryResponse(
        batch_id=batch_id,
        filename=filename,
        total_rows=len(rows_to_insert),
        normal_count=normal_count,
        medium_count=medium_count,
        high_count=high_count,
        failure_count=high_count,
        model_name=model_name,
        out_of_range_count=out_of_range_count,
        preview=preview,
    )


@app.get("/api/predictions")
def list_predictions(
    search: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=15, ge=1, le=200),
):
    where: list[str] = []
    params: list = []

    if search and search.strip():
        like = f"%{search.strip()}%"
        where.append("(p.product_id LIKE %s OR b.filename LIKE %s)")
        params.extend([like, like])

    if risk_level in {"Rendah", "Sedang", "Tinggi"}:
        where.append("p.risk_level = %s")
        params.append(risk_level)

    if source == "manual":
        where.append("p.batch_id IS NULL")
    elif source == "batch":
        where.append("p.batch_id IS NOT NULL")

    if date_from:
        where.append("DATE(p.created_at) >= %s")
        params.append(date_from)

    if date_to:
        where.append("DATE(p.created_at) <= %s")
        params.append(date_to)

    clause = f"WHERE {' AND '.join(where)}" if where else ""
    offset = (page - 1) * limit

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM predictions p
                LEFT JOIN prediction_batches b ON b.id = p.batch_id
                {clause}
                """,
                params,
            )
            total = int(cur.fetchone()["total"])

            cur.execute(
                f"""
                SELECT
                    p.id, p.batch_id,
                    CASE WHEN p.batch_id IS NULL THEN 'manual' ELSE 'batch' END AS source,
                    b.filename,
                    p.product_id, p.type,
                    p.air_temp_k, p.process_temp_k, p.rotational_speed_rpm,
                    p.torque_nm, p.tool_wear_min,
                    p.prediction, p.risk_score, p.risk_level, p.model_name, p.created_at
                FROM predictions p
                LEFT JOIN prediction_batches b ON b.id = p.batch_id
                {clause}
                ORDER BY p.created_at DESC, p.id DESC
                LIMIT %s OFFSET %s
                """,
                [*params, limit, offset],
            )
            items = cur.fetchall()

    for item in items:
        item["created_at"] = serialize_dt(item["created_at"])
        item["risk_score"] = round(float(item["risk_score"]), 4)
        item["label"] = "Berpotensi Gagal" if item["prediction"] == 1 else "Normal"

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": max(1, (total + limit - 1) // limit),
    }


@app.get("/api/dashboard/summary")
def dashboard_summary():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN risk_level = 'Rendah' THEN 1 ELSE 0 END) AS rendah,
                    SUM(CASE WHEN risk_level = 'Sedang' THEN 1 ELSE 0 END) AS sedang,
                    SUM(CASE WHEN risk_level = 'Tinggi' THEN 1 ELSE 0 END) AS tinggi,
                    SUM(CASE WHEN prediction = 1 THEN 1 ELSE 0 END) AS failure_count,
                    AVG(risk_score) AS avg_risk_score,
                    AVG(air_temp_k) AS avg_air_temp,
                    AVG(process_temp_k) AS avg_process_temp,
                    AVG(torque_nm) AS avg_torque,
                    AVG(tool_wear_min) AS avg_tool_wear
                FROM predictions
                """
            )
            stats = cur.fetchone()

            cur.execute("SELECT COUNT(*) AS total_batches FROM prediction_batches")
            total_batches = int(cur.fetchone()["total_batches"])

            cur.execute(
                """
                SELECT
                    p.id, p.product_id, p.type, p.risk_score, p.risk_level,
                    p.torque_nm, p.tool_wear_min, p.rotational_speed_rpm,
                    p.air_temp_k, p.process_temp_k, p.created_at,
                    CASE WHEN p.batch_id IS NULL THEN 'manual' ELSE 'batch' END AS source
                FROM predictions p
                WHERE p.risk_level IN ('Tinggi', 'Sedang')
                ORDER BY p.risk_score DESC, p.created_at DESC
                LIMIT 6
                """
            )
            alerts = cur.fetchall()

            # 10-bin distribution of risk_score (0.0–1.0) for Chart.js.
            cur.execute(
                """
                SELECT LEAST(9, FLOOR(risk_score * 10)) AS bucket, COUNT(*) AS cnt
                FROM predictions
                GROUP BY bucket
                ORDER BY bucket
                """
            )
            hist_rows = cur.fetchall()

            # Recent trend points (latest 15 predictions).
            cur.execute(
                """
                SELECT id, product_id, risk_score, air_temp_k, process_temp_k, created_at
                FROM predictions
                ORDER BY created_at DESC, id DESC
                LIMIT 15
                """
            )
            recent_rows = list(reversed(cur.fetchall()))

    for a in alerts:
        a["created_at"] = serialize_dt(a["created_at"])
        a["risk_score"] = round(float(a["risk_score"]), 4)

    for r in recent_rows:
        r["created_at"] = serialize_dt(r["created_at"])
        r["risk_score"] = round(float(r["risk_score"]), 4)

    bins = [0] * 10
    for h in hist_rows:
        bins[int(h["bucket"])] = int(h["cnt"])

    total = int(stats["total"] or 0)
    return {
        "total_predictions": total,
        "total_batches": total_batches,
        "counts": {
            "Rendah": int(stats["rendah"] or 0),
            "Sedang": int(stats["sedang"] or 0),
            "Tinggi": int(stats["tinggi"] or 0),
        },
        "failure_count": int(stats["failure_count"] or 0),
        "avg_risk_score": round(float(stats["avg_risk_score"] or 0.0), 4),
        "avg_sensors": {
            "air_temp_k": round(float(stats["avg_air_temp"] or 0.0), 2),
            "process_temp_k": round(float(stats["avg_process_temp"] or 0.0), 2),
            "torque_nm": round(float(stats["avg_torque"] or 0.0), 2),
            "tool_wear_min": round(float(stats["avg_tool_wear"] or 0.0), 1),
        },
        "thresholds": {
            "T_medium": state["t_medium"],
            "T_high": state["t_high"],
        },
        "model_name": state["model_name"],
        "risk_histogram": {
            "labels": [f"{i*10}-{(i+1)*10}%" for i in range(10)],
            "values": bins,
        },
        "recent_alerts": alerts,
        "recent_trend": recent_rows,
    }
