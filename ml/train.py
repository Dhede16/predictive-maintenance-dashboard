"""Offline ML training pipeline for AI4I 2020 Predictive Maintenance.

Trains Random Forest, XGBoost, and LightGBM on strictly whitelisted sensor features
(excluding IDs and failure-mode leakage flags), calibrates early-warning thresholds
via out-of-fold PR curves on the training set, saves .pkl pipelines and metrics.json,
and generates evaluation plots in reports/.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "ai4i2020.csv"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"

TARGET_COL = "Machine failure"
LEAKAGE_COLS = {"UDI", "Product ID", "TWF", "HDF", "PWF", "OSF", "RNF", TARGET_COL}
CAT_COLS = ["Type"]
NUM_COLS = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]
FEATURE_COLS = CAT_COLS + NUM_COLS

# Safety check: guarantee zero leakage columns enter the feature whitelist.
assert not (set(FEATURE_COLS) & LEAKAGE_COLS), "Leakage column found in FEATURE_COLS!"

MODEL_FILES = {
    "random_forest": "rf.pkl",
    "xgboost": "xgb.pkl",
    "lightgbm": "lgbm.pkl",
}


def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    df.columns = [c.lstrip("\ufeff").strip() for c in df.columns]
    assert not any("\ufeff" in c for c in df.columns), "BOM still present in column names"
    missing = set(FEATURE_COLS + [TARGET_COL]) - set(df.columns)
    assert not missing, f"Missing required columns: {missing}"
    assert df[FEATURE_COLS + [TARGET_COL]].isna().sum().sum() == 0, "Unexpected NaN values"
    return df


def make_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "cat",
                OneHotEncoder(categories=[["L", "M", "H"]], handle_unknown="ignore", sparse_output=False),
                CAT_COLS,
            ),
            ("num", "passthrough", NUM_COLS),
        ],
        verbose_feature_names_out=False,
    )


def build_models(scale_pos_weight: float) -> dict[str, Pipeline]:
    return {
        "random_forest": Pipeline(
            [
                ("prep", make_preprocessor()),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=300,
                        class_weight="balanced",
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
        "xgboost": Pipeline(
            [
                ("prep", make_preprocessor()),
                (
                    "clf",
                    XGBClassifier(
                        n_estimators=300,
                        max_depth=5,
                        learning_rate=0.05,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        scale_pos_weight=scale_pos_weight,
                        eval_metric="aucpr",
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
        "lightgbm": Pipeline(
            [
                ("prep", make_preprocessor()),
                (
                    "clf",
                    LGBMClassifier(
                        n_estimators=300,
                        learning_rate=0.05,
                        num_leaves=31,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        scale_pos_weight=scale_pos_weight,
                        random_state=42,
                        n_jobs=-1,
                        verbose=-1,
                    ),
                ),
            ]
        ),
    }


def calibrate_thresholds(y_true: np.ndarray, y_prob: np.ndarray) -> tuple[float, float]:
    """Derive T_high (best F1) and T_medium (recall >= 0.90) from a PR curve."""
    precision, recall, thresholds = precision_recall_curve(y_true, y_prob)
    # Align precision/recall arrays with thresholds (last element has no threshold).
    p, r = precision[:-1], recall[:-1]
    f1 = np.where((p + r) > 0, 2 * p * r / (p + r), 0.0)
    best_idx = int(np.argmax(f1))
    t_high = float(thresholds[best_idx])

    high_recall_mask = r >= 0.90
    if np.any(high_recall_mask):
        # Choose the highest threshold that still achieves >= 90% recall.
        t_medium = float(thresholds[high_recall_mask][-1])
    else:
        t_medium = float(0.5 * t_high)

    # Ensure T_medium stays strictly below T_high for a meaningful warning band.
    if t_medium >= t_high:
        t_medium = float(0.5 * t_high)

    return round(t_medium, 4), round(t_high, 4)


def aggregate_feature_importance(pipeline: Pipeline) -> list[dict[str, float | str]]:
    prep: ColumnTransformer = pipeline.named_steps["prep"]
    clf = pipeline.named_steps["clf"]
    raw_names = list(prep.get_feature_names_out())
    raw_importances = np.asarray(clf.feature_importances_, dtype=float)

    grouped: dict[str, float] = {col: 0.0 for col in FEATURE_COLS}
    for name, val in zip(raw_names, raw_importances):
        if name.startswith("Type_"):
            grouped["Type"] += float(val)
        elif name in grouped:
            grouped[name] += float(val)

    total = sum(grouped.values()) or 1.0
    items = [
        {"feature": feat, "importance": round(val / total, 4)}
        for feat, val in grouped.items()
    ]
    return sorted(items, key=lambda x: x["importance"], reverse=True)


def save_plots(
    results: dict[str, dict],
    pr_data: dict[str, tuple[np.ndarray, np.ndarray, float]],
    best_name: str,
    best_importance: list[dict],
    best_cm: list[list[int]],
) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # 1. Model comparison bar chart
    metric_keys = ["accuracy", "precision", "recall", "f1", "pr_auc"]
    rows = []
    for name, res in results.items():
        for mk in metric_keys:
            rows.append({"Model": name, "Metric": mk.upper(), "Score": res[mk]})
    plot_df = pd.DataFrame(rows)
    plt.figure(figsize=(9, 5))
    ax = sns.barplot(data=plot_df, x="Metric", y="Score", hue="Model", palette="Blues_d")
    ax.set_ylim(0, 1.08)
    ax.set_title("Perbandingan Performa Model (Test Set, Threshold Terkalibrasi)")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "model_comparison.png", dpi=150)
    plt.close()

    # 2. PR curves
    plt.figure(figsize=(7, 5))
    for name, (prec, rec, ap) in pr_data.items():
        plt.plot(rec, prec, lw=2, label=f"{name} (PR-AUC = {ap:.4f})")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Precision-Recall Curve (Test Set)")
    plt.legend(loc="lower left")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "pr_curves.png", dpi=150)
    plt.close()

    # 3. Feature importance (best model)
    fi_df = pd.DataFrame(best_importance)
    plt.figure(figsize=(8, 4.5))
    sns.barplot(data=fi_df, x="importance", y="feature", color="#2563EB")
    plt.xlabel("Normalized Importance")
    plt.ylabel("")
    plt.title(f"Feature Importance — {best_name}")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "feature_importance.png", dpi=150)
    plt.close()

    # 4. Confusion matrix (best model)
    plt.figure(figsize=(5, 4.2))
    sns.heatmap(
        best_cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Normal (0)", "Gagal (1)"],
        yticklabels=["Normal (0)", "Gagal (1)"],
    )
    plt.xlabel("Prediksi")
    plt.ylabel("Aktual")
    plt.title(f"Confusion Matrix — {best_name}")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "confusion_matrix.png", dpi=150)
    plt.close()


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    df = load_data()

    X = df[FEATURE_COLS].copy()
    y = df[TARGET_COL].astype(int).to_numpy()
    assert not (set(X.columns) & LEAKAGE_COLS), "Leakage column detected in X!"

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    neg = int((y_train == 0).sum())
    pos = int((y_train == 1).sum())
    scale_pos_weight = neg / pos

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    models = build_models(scale_pos_weight)

    results: dict[str, dict] = {}
    pr_data: dict[str, tuple[np.ndarray, np.ndarray, float]] = {}
    fitted_models: dict[str, Pipeline] = {}

    for name, pipe in models.items():
        # Out-of-fold probabilities on train set only for unbiased threshold calibration.
        oof_prob = cross_val_predict(
            pipe, X_train, y_train, cv=cv, method="predict_proba", n_jobs=-1
        )[:, 1]
        t_medium, t_high = calibrate_thresholds(y_train, oof_prob)

        pipe.fit(X_train, y_train)
        fitted_models[name] = pipe

        y_prob = pipe.predict_proba(X_test)[:, 1]
        y_pred = (y_prob >= t_high).astype(int)
        y_pred_05 = (y_prob >= 0.5).astype(int)

        ap = float(average_precision_score(y_test, y_prob))
        prec_curve, rec_curve, _ = precision_recall_curve(y_test, y_prob)
        pr_data[name] = (prec_curve, rec_curve, ap)

        cm = confusion_matrix(y_test, y_pred).tolist()
        results[name] = {
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
            "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
            "pr_auc": round(ap, 4),
            "f1_at_0_5": round(float(f1_score(y_test, y_pred_05, zero_division=0)), 4),
            "t_medium": t_medium,
            "t_high": t_high,
            "confusion_matrix": cm,
            "model_file": MODEL_FILES[name],
        }

        joblib.dump(pipe, MODELS_DIR / MODEL_FILES[name])
        print(
            f"[{name}] PR-AUC={ap:.4f} | F1={results[name]['f1']:.4f} | "
            f"Prec={results[name]['precision']:.4f} | Rec={results[name]['recall']:.4f} | "
            f"Acc={results[name]['accuracy']:.4f} | T_med={t_medium} T_high={t_high}"
        )

    best_name = max(
        results,
        key=lambda n: (results[n]["pr_auc"], results[n]["f1"], results[n]["recall"]),
    )
    best_res = results[best_name]
    best_importance = aggregate_feature_importance(fitted_models[best_name])

    feature_ranges = {
        col: {
            "min": round(float(df[col].min()), 2),
            "max": round(float(df[col].max()), 2),
            "mean": round(float(df[col].mean()), 2),
            "std": round(float(df[col].std()), 2),
        }
        for col in NUM_COLS
    }

    payload = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "best_model": best_name,
        "best_model_file": MODEL_FILES[best_name],
        "thresholds": {
            "T_medium": best_res["t_medium"],
            "T_high": best_res["t_high"],
        },
        "feature_cols": FEATURE_COLS,
        "numeric_cols": NUM_COLS,
        "categorical_cols": CAT_COLS,
        "feature_ranges": feature_ranges,
        "dataset_stats": {
            "total_rows": int(len(df)),
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
            "failure_count": int(y.sum()),
            "failure_rate": round(float(y.mean()), 4),
            "type_distribution": df["Type"].value_counts().to_dict(),
        },
        "models": results,
        "feature_importance": best_importance,
    }

    metrics_path = MODELS_DIR / "metrics.json"
    metrics_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    save_plots(results, pr_data, best_name, best_importance, best_res["confusion_matrix"])
    print(f"\nBest model selected: {best_name} ({MODEL_FILES[best_name]})")
    print(f"Saved metrics to {metrics_path} and plots to {REPORTS_DIR}")


if __name__ == "__main__":
    main()
