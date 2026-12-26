# AI4I 2020 — Predictive Maintenance Dashboard

Dashboard web MVP (tanpa login) untuk memprediksi potensi kegagalan mesin tambang berdasarkan dataset **AI4I 2020 Predictive Maintenance** (`data/ai4i2020.csv`).

## Arsitektur & Stack
- **ML Pipeline (`ml/train.py`)**: Python, Pandas, Scikit-learn, XGBoost, LightGBM, Matplotlib, Seaborn.
- **Backend API (`backend/`)**: FastAPI, Pydantic, PyMySQL (MySQL/MariaDB via XAMPP).
- **Frontend (`frontend/`)**: Vue 3, Tailwind CSS, Chart.js, Vite.

## Hasil Evaluasi Model (Test Set — 2.000 baris, bebas data leakage)
Kolom ID dan mode kegagalan (`UDI`, `Product ID`, `TWF`, `HDF`, `PWF`, `OSF`, `RNF`) dibuang sebelum split data. Threshold dikalibrasi via *out-of-fold Precision-Recall curve* di data training.

| Model | PR-AUC | F1-Score | Precision | Recall | Accuracy | T_medium | T_high |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Random Forest | 74,85% | 68,66% | 69,70% | 67,65% | 97,90% | 0,1367 | 0,4900 |
| XGBoost | 82,86% | 74,81% | 77,78% | 72,06% | 98,35% | 0,0675 | 0,7520 |
| **LightGBM (Aktif)** | **83,86%** | **77,27%** | **79,69%** | **75,00%** | **98,50%** | **0,0070** | **0,5731** |

Grafik evaluasi tersimpan di folder `reports/`.

## Cara Menjalankan

### 1. Prasyarat
- XAMPP MySQL/MariaDB aktif (default `127.0.0.1:3306`, user `root`, tanpa password). Bisa dioverride lewat env var `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`.
- Python 3.10+ (sudah tersedia `.venv`) & Node.js 18+.

### 2. Install & Training Ulang Model (Opsional)
Model `.pkl` dan `models/metrics.json` sudah tersedia di repo. Jika ingin melatih ulang:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ml\train.py
```

### 3. Jalankan Backend (FastAPI)
Database `predictive_maintenance` dan tabel (`prediction_batches`, `predictions`) dibuat otomatis saat startup.
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

### 4. Jalankan Frontend (Vue.js)
```powershell
cd frontend
npm install
npm run dev
```
Buka `http://localhost:5173`. Vite mem-proxy `/api` ke `http://127.0.0.1:8000`.

## Menjalankan Pengujian Otomatis
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_api.py -v
```
