# Product Requirements Document (PRD)
## Predictive Maintenance Dashboard — AI4I 2020 (Mesin Tambang)

---

## 1. Ringkasan Produk
Aplikasi web dashboard untuk memprediksi potensi kegagalan mesin tambang berdasarkan dataset **AI4I 2020 Predictive Maintenance** (`data/ai4i2020.csv`, 10.000 baris). Sistem menyediakan:
- Prediksi tunggal via input parameter sensor.
- Prediksi massal via unggah file CSV atau Excel (`.xlsx`/`.xls`).
- Sistem peringatan dini (*early warning*) dan tingkat risiko mesin.
- Identifikasi faktor paling berpengaruh terhadap kerusakan (*feature importance*).
- Riwayat hasil prediksi dan peringatan yang tersimpan di database.

Aplikasi ini bersifat **MVP internal tanpa login/autentikasi**.

---

## 2. Tujuan & Metrik Keberhasilan
| Tujuan | Indikator |
| --- | --- |
| Memprediksi kegagalan mesin | Model utama (`.pkl`) mampu mengklasifikasikan `Machine failure` (0 = Normal, 1 = Berpotensi Gagal) beserta probabilitas risiko. |
| Mengidentifikasi faktor utama | Dashboard menampilkan peringkat pengaruh fitur dari model terbaik (serta ringkasan perbandingan 3 model). |
| Sistem peringatan dini | Setiap prediksi otomatis diberi level risiko (mis. `Rendah` / `Sedang` / `Tinggi`) dan memicu alert jika melewati ambang batas. |
| Monitoring riwayat | Seluruh hasil prediksi (tunggal maupun batch) tercatat dan dapat dicari/difilter di database. |

**Target evaluasi model (karena kelas kegagalan jarang / *imbalanced*):**
- **Accuracy** — performa keseluruhan (referensi saja, bukan penentu utama).
- **Precision** — ketepatan peringatan kerusakan (*false alarm* rendah).
- **Recall** — kemampuan menemukan kerusakan yang benar-benar terjadi (*missed failure* rendah).
- **F1-score** — keseimbangan Precision dan Recall.
- **PR-AUC** — metrik utama performa pada kelas positif minoritas.

---

## 3. Ruang Lingkup MVP

### Termasuk (In-Scope)
- Eksplorasi data, training, evaluasi, dan perbandingan 3 model secara terpisah (script/notebook offline):
  1. **Random Forest** (baseline)
  2. **XGBoost**
  3. **LightGBM**
- Ketiga model disimpan sebagai file `.pkl` untuk dokumentasi perbandingan; **1 model terbaik** (berdasarkan Recall, Precision, F1-score, PR-AUC) dipilih sebagai model utama yang dimuat oleh FastAPI.
- Input prediksi tunggal (form parameter sensor).
- Input prediksi massal via upload file CSV / Excel (`.xlsx`, `.xls`) dengan hasil prediksi dan opsi ekspor/lihat per baris.
- Sistem peringatan dini (*early warning*) berbasis probabilitas risiko.
- Halaman/panel riwayat prediksi dan alert (filter & pencarian).
- Penyimpanan hasil prediksi ke MySQL/MariaDB (XAMPP).
- Tanpa autentikasi/login.

### Tidak Termasuk (Out-of-Scope MVP)
- Login, registrasi, role/permission user.
- Fitur training ulang (*retrain*) atau tuning model dari dashboard.
- Koneksi sensor IoT/SCADA real-time (streaming).
- Notifikasi eksternal (SMS, WhatsApp, email).

---

## 4. Tech Stack
| Layer | Teknologi |
| --- | --- |
| Backend / API | Python, FastAPI, Pydantic |
| ML & Data Science | Python, Pandas, NumPy, Scikit-learn, XGBoost, LightGBM, Matplotlib, Seaborn |
| Database | MySQL / MariaDB (via XAMPP) |
| Frontend | Vue.js, Tailwind CSS, Chart.js |
| Format Model | `.pkl` (joblib/pickle) |

---

## 5. Spesifikasi Dataset & Fitur Model
Sumber data: `data/ai4i2020.csv` (**10.000 baris, 0 missing value, 0 duplikat `Product ID`**).

> **Catatan teknis file:** Header kolom pertama (`UDI`) memiliki **UTF-8 BOM** (`\ufeffUDI`). Semua kode baca CSV wajib memakai `encoding="utf-8-sig"` agar nama kolom terbaca bersih.

**Distribusi aktual dataset:**
- **Target `Machine failure`:** `0` = 9.661 (96,61%), `1` = 339 (**3,39%**, sangat *imbalanced*).
- **Kategori `Type`:** `L` = 6.000 (60,0%), `M` = 2.997 (29,97%), `H` = 1.003 (10,03%).
- **Mode kegagalan (kolom *leakage*):** `TWF`=46, `HDF`=115, `PWF`=95, `OSF`=98, `RNF`=19. Sebanyak **330 dari 339** kasus `Machine failure = 1` memiliki minimal satu flag mode ini (terbukti *data leakage* berat jika dipakai sebagai input).

| Kolom Dataset | Peran | Tipe | Rentang Data Aktual | Keterangan |
| --- | --- | --- | --- | --- |
| `UDI` | ID (bukan fitur) | integer | 1 – 10.000 | Nomor urut baris (ada UTF-8 BOM di file) |
| `Product ID` | ID / referensi | string | unik | Kode produk/mesin (mis. `M14860`, `L47181`) |
| `Type` | **Fitur input** | kategori (`L`, `M`, `H`) | `L`/`M`/`H` | Kualitas/tipe produk mesin |
| `Air temperature [K]` | **Fitur input** | float | 295,3 – 304,5 (mean 300,00) | Suhu udara (Kelvin) |
| `Process temperature [K]` | **Fitur input** | float | 305,7 – 313,8 (mean 310,01) | Suhu proses (Kelvin) |
| `Rotational speed [rpm]` | **Fitur input** | integer | 1.168 – 2.886 (mean 1.538,78) | Kecepatan putar (rpm) |
| `Torque [Nm]` | **Fitur input** | float | 3,8 – 76,6 (mean 39,99) | Torsi (Nm) |
| `Tool wear [min]` | **Fitur input** | integer | 0 – 253 (mean 107,95) | Lama keausan alat (menit) |
| `Machine failure` | **Target** | binary (`0`/`1`) | 339 positif (3,39%) | Label kegagalan mesin |
| `TWF`, `HDF`, `PWF`, `OSF`, `RNF` | **Dihapus dari input** | binary (`0`/`1`) | 0/1 | Jenis kegagalan (*data leakage* jika dipakai sebagai fitur prediksi) |

### Aturan Level Risiko (Early Warning) — Kalibrasi Threshold
Karena kelas positif hanya **3,39%**, ambang batas `risk_score` (0,00 – 1,00) **tidak dipatok angka tebakan**, melainkan dikalibrasi dari **kurva Precision-Recall (PR curve)** model terbaik saat training offline dan disimpan di `models/metrics.json`:
- `T_high` (*Critical / Alert*): threshold optimal **F1-score** pada validation/test PR curve (target keseimbangan terbaik antara menemukan kerusakan dan menekan *false alarm*).
- `T_medium` (*At Risk / Waspada*): threshold **high-recall** (mis. titik di kurva PR dengan recall >= 0,90 atau `0,5 * T_high` sebagai pengingat dini).
- Pembagian level:
  - **Rendah / Normal (`Healthy`)**: `risk_score < T_medium`
  - **Sedang / Waspada (`At Risk`)**: `T_medium <= risk_score < T_high`
  - **Tinggi / Bahaya (`Critical` / Alert)**: `risk_score >= T_high` (memicu catatan peringatan dini)

FastAPI wajib membaca `T_medium` dan `T_high` dari `models/metrics.json` (bukan hardcode).

---

## 6. Alur Sistem & Arsitektur
```text
[Offline Pipeline: Python Script/Notebook]
  data/ai4i2020.csv -> Preprocessing -> Train RF, XGBoost, LightGBM
  -> Evaluasi (Accuracy, Precision, Recall, F1, PR-AUC) + Plot (Matplotlib/Seaborn)
  -> Simpan: models/rf.pkl, models/xgb.pkl, models/lgbm.pkl + models/metrics.json
  -> Pilih 1 model utama untuk dipakai API

[Runtime Web App]
  Vue.js + Tailwind + Chart.js
      |  REST API (JSON / Multipart CSV & Excel)
      v
  FastAPI + Pydantic (load 1 model .pkl sekali saat startup)
      |
      v
  MySQL / MariaDB (XAMPP)  <-- simpan & baca riwayat prediksi + alert
```

---

## 7. Kebutuhan Fungsional (Halaman & UI)
Mengacu pada referensi visual di folder `refrence-ui/`:

1. **Dashboard Ringkasan** *(ref: `refrence-ui/dashboard.png`)*
   - KPI / *gauge* tingkat risiko & status kesehatan mesin (Normal, Waspada, Kritis) menggunakan Chart.js.
   - Grafik tren suhu/parameter atau distribusi probabilitas risiko.
   - Panel **Early Warning / Abnormal Readings** yang menampilkan prediksi berisiko tinggi terbaru.
   - Panel **AI Insights / Feature Importance**: faktor sensor paling berpengaruh terhadap kerusakan + ringkasan perbandingan metrik 3 model (Random Forest, XGBoost, LightGBM) yang dibaca dari hasil evaluasi offline.

2. **Prediksi Kegagalan — Tunggal & Massal** *(ref: `refrence-ui/failure-predict.png`)*
   - **Tab/Mode Input Manual:** form sederhana dengan input `Product ID` (opsional), `Type` (`L`/`M`/`H`), `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, dan `Tool wear [min]`, divalidasi oleh Pydantic.
   - **Tab/Mode Import Dataset:** unggah file `.csv`, `.xlsx`, atau `.xls` dengan kolom fitur yang sesuai. Sistem memvalidasi kolom wajib, memprediksi seluruh baris sekaligus, menampilkan ringkasan (jumlah Normal/Waspada/Kritis), dan menyimpan ke database.
   - **Output Prediksi:** status prediksi (`Normal` / `Berpotensi Gagal`), probabilitas risiko (%), level risiko (`Rendah` / `Sedang` / `Tinggi`), dan indikator alert bila risiko tinggi.

3. **Riwayat Prediksi & Peringatan Dini** *(ref: `refrence-ui/alet-and-history.png` & `refrence-ui/device-management.png`)*
   - Tabel berhalaman (*paginated*) berisi seluruh riwayat prediksi tunggal dan batch.
   - Kolom minimal: waktu prediksi, sumber (`manual`/`batch`), `Product ID`, parameter sensor utama, hasil prediksi, `risk_score`, level risiko/status alert.
   - Filter & pencarian berdasarkan `Product ID`/nama file, level risiko (`Rendah`/`Sedang`/`Tinggi`), sumber (`manual`/`batch`), dan tanggal.
   - Tombol ekspor hasil riwayat/batch ke CSV (opsional ringan).

---

## 8. Rancangan Database (MySQL / XAMPP)
Gunakan skema minimal yang cukup untuk MVP (2 tabel):

### `prediction_batches`
Mencatat metadata setiap unggahan CSV/Excel.
| Kolom | Tipe | Keterangan |
| --- | --- | --- |
| `id` | INT AUTO_INCREMENT PK | ID batch |
| `filename` | VARCHAR(255) | Nama file yang diunggah |
| `total_rows` | INT | Jumlah baris diproses |
| `failure_count` | INT | Jumlah baris diprediksi gagal |
| `created_at` | DATETIME | Waktu upload |

### `predictions`
Menyimpan hasil prediksi tunggal maupun baris dari batch.
| Kolom | Tipe | Keterangan |
| --- | --- | --- |
| `id` | INT AUTO_INCREMENT PK | ID prediksi |
| `batch_id` | INT NULL FK | `NULL` jika input manual, merujuk ke `prediction_batches.id` jika batch |
| `product_id` | VARCHAR(50) NULL | Kode mesin/produk (opsional untuk manual) |
| `type` | CHAR(1) | `L`, `M`, atau `H` |
| `air_temp_k` | FLOAT | `Air temperature [K]` |
| `process_temp_k` | FLOAT | `Process temperature [K]` |
| `rotational_speed_rpm` | INT | `Rotational speed [rpm]` |
| `torque_nm` | FLOAT | `Torque [Nm]` |
| `tool_wear_min` | INT | `Tool wear [min]` |
| `prediction` | TINYINT(1) | `0` = Normal, `1` = Berpotensi Gagal |
| `risk_score` | FLOAT | Probabilitas kelas gagal (0.0 – 1.0) |
| `risk_level` | VARCHAR(16) | `Rendah`, `Sedang`, atau `Tinggi` |
| `model_name` | VARCHAR(50) | Nama model yang dipakai (mis. `xgboost`) |
| `created_at` | DATETIME | Waktu prediksi |

---

## 9. Kontrak API (FastAPI)
| Method | Endpoint | Fungsi |
| --- | --- | --- |
| `GET` | `/api/health` | Status API & nama model `.pkl` yang sedang aktif |
| `GET` | `/api/model-info` | Metrik evaluasi 3 model, model aktif, dan data *feature importance* |
| `POST` | `/api/predict` | Prediksi 1 data sensor (body JSON tervalidasi Pydantic), simpan ke DB, kembalikan hasil & level risiko |
| `POST` | `/api/predict/batch` | Upload file CSV/Excel (`multipart/form-data`), validasi kolom, prediksi massal, simpan batch & baris ke DB |
| `GET` | `/api/predictions` | Ambil riwayat prediksi dengan filter (`search`, `risk_level`, `source`, `date_from`, `date_to`, `page`, `limit`) |
| `GET` | `/api/dashboard/summary` | Statistik ringkas untuk dashboard (total prediksi, distribusi level risiko, daftar alert terbaru) |

---

## 10. Kebutuhan Non-Fungsional & Validasi
- **Validasi input:** Pydantic menolak nilai kosong, tipe salah, `Type` selain `L`/`M`/`H`, serta nilai numerik tidak wajar (mis. `rotational_speed_rpm <= 0`, `tool_wear_min < 0`). Untuk parameter di luar rentang data training (lihat Bagian 5), API tetap bisa memprediksi tetapi menandai peringatan *out-of-range* di response agar pengguna sadar potensi penurunan akurasi.
- **Validasi upload:** Hanya menerima ekstensi `.csv`, `.xlsx`, `.xls` dengan `encoding="utf-8-sig"` untuk CSV; periksa keberadaan seluruh kolom fitur wajib sebelum menjalankan prediksi dan kembalikan pesan error yang jelas jika kolom kurang atau berisi nilai invalid. Batasi ukuran file (mis. maks. 5 MB / 10.000 baris per upload) untuk mencegah timeout tanpa *background queue*.
- **Performa:** Model `.pkl` dan `models/metrics.json` dimuat satu kali saat startup FastAPI (bukan per request).
- **Tanpa Auth:** Karena aplikasi lokal/internal MVP, tidak ada login atau manajemen sesi.

### Status Environment (`.venv`)
- **Sudah terpasang:** `numpy` (2.5.5), `pandas` (3.1.2), `scikit-learn` (1.10.0), `scipy` (1.18.1), `joblib` (1.6.0), `cloudpickle` (3.1.3).
- **Belum terpasang (tahap ML/plot):** `xgboost`, `lightgbm`, `matplotlib`, `seaborn`.
- **Belum terpasang (tahap Backend API):** `fastapi`, `uvicorn`, `pydantic`, `python-multipart`, `openpyxl`, driver MySQL (`pymysql` atau `mysql-connector-python`).

---

## 11. Risiko & Solusi Mitigasi
| Risiko | Dampak | Solusi Mitigasi |
| --- | --- | --- |
| **Data imbalance (3,39% positif)** | Accuracy terlihat tinggi (~96%) padahal gagal mendeteksi kerusakan | Gunakan `stratify=y`, penyeimbang kelas (`class_weight="balanced"` / `scale_pos_weight`), dan pilih model utama + threshold berdasarkan **PR-AUC, Recall, Precision, dan F1-score**. |
| **Data leakage (`TWF`/`HDF`/`PWF`/`OSF`/`RNF`)** | Skor evaluasi palsu terlalu tinggi; gagal total di produksi karena kolom ini tidak ada sebelum mesin rusak | Whitelist ketat hanya 6 fitur input (`Type` + 5 sensor); buang `UDI`, `Product ID`, dan 5 kolom mode kegagalan sebelum split data, serta tambahkan `assert` otomatis di script training. |
| **UTF-8 BOM pada CSV (`\ufeffUDI`)** | Parser kolom `UDI` gagal atau memunculkan error nama kolom | Wajib gunakan `encoding="utf-8-sig"` saat membaca file CSV di pipeline ML maupun endpoint upload FastAPI. |
| **Ambang batas risiko tidak terkalibrasi** | Terlalu banyak *false alarm* atau kerusakan terlewat | Kalibrasi `T_high` (F1 optimal) dan `T_medium` (*high-recall* / peringatan dini) dari kurva PR model terbaik, simpan di `models/metrics.json`, dan baca dinamis di FastAPI. |
| **Generalisasi domain & *out-of-range*** | Dataset sintetis AI4I 2020 berbeda dengan sensor mesin tambang sungguhan | Sertakan pengecekan rentang training pada API/UI (warning bila input di luar distribusi training) dan kalibrasi ulang jika data mesin tambang asli tersedia. |
| **Ukuran file batch besar** | Timeout pada HTTP request tanpa *background queue* | Batasi ukuran/jumlah baris upload pada MVP (mis. maks. 5 MB / 10.000 baris) dengan pesan error yang informatif. |
