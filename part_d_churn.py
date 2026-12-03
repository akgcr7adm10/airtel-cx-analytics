from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


BASE_DIR = Path(__file__).resolve().parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
OUT_DIR = BASE_DIR / "outputs"
SEED = 42


def build_feature_table(subs_df: pd.DataFrame, tickets_df: pd.DataFrame) -> pd.DataFrame:
    ticket_agg = (
        tickets_df.groupby("subscriber_id", as_index=False)
        .agg(
            ticket_count=("ticket_id", "count"),
            avg_resolution_hours=("resolution_hours", "mean"),
            total_refund_inr=("refund_inr", "sum"),
        )
    )
    merged = subs_df.merge(ticket_agg, on="subscriber_id", how="left")
    merged["ticket_count"] = merged["ticket_count"].fillna(0).astype(int)
    merged["avg_resolution_hours"] = merged["avg_resolution_hours"].fillna(0.0).round(2)
    merged["total_refund_inr"] = merged["total_refund_inr"].fillna(0.0).round(2)
    merged["bill_per_gb_inr"] = np.where(
        merged["data_used_gb"] > 0,
        (merged["total_bill_inr"] / merged["data_used_gb"]).round(2),
        merged["total_bill_inr"],
    )
    return merged


def make_preprocessor(numeric_cols: list[str], categorical_cols: list[str]) -> ColumnTransformer:
    num_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("ohe", OneHotEncoder(handle_unknown="ignore")),
    ])
    return ColumnTransformer([
        ("num", num_pipe, numeric_cols),
        ("cat", cat_pipe, categorical_cols),
    ])


def evaluate_model(name: str, estimator, X_train, X_test, y_train, y_test, cv) -> dict:
    cv_scores = cross_val_score(estimator, X_train, y_train, cv=cv, scoring="roc_auc")
    estimator.fit(X_train, y_train)
    preds = estimator.predict(X_test)
    probs = estimator.predict_proba(X_test)[:, 1]
    return {
        "model": name,
        "cv_roc_auc_mean": round(float(np.mean(cv_scores)), 4),
        "cv_roc_auc_std": round(float(np.std(cv_scores)), 4),
        "test_accuracy": round(float(accuracy_score(y_test, preds)), 4),
        "test_precision": round(float(precision_score(y_test, preds, zero_division=0)), 4),
        "test_recall": round(float(recall_score(y_test, preds, zero_division=0)), 4),
        "test_f1": round(float(f1_score(y_test, preds, zero_division=0)), 4),
        "test_roc_auc": round(float(roc_auc_score(y_test, probs)), 4),
    }


def run_part_d() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    subs_df = pd.read_csv(CLEAN_DIR / "subscribers_clean.csv")
    tickets_df = pd.read_csv(CLEAN_DIR / "tickets_clean.csv")

    df = build_feature_table(subs_df, tickets_df)
    numeric_cols = [
        "tenure_months",
        "base_charge_inr",
        "extra_charge_inr",
        "total_bill_inr",
        "data_used_gb",
        "voice_mins",
        "ticket_count",
        "avg_resolution_hours",
        "total_refund_inr",
        "bill_per_gb_inr",
    ]
    categorical_cols = ["metro", "plan_id"]
    target_col = "churn"

    X = df[numeric_cols + categorical_cols]
    y = df[target_col].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=SEED, stratify=y
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    prep = make_preprocessor(numeric_cols, categorical_cols)
    log_pipe = Pipeline([
        ("prep", prep),
        ("clf", LogisticRegression(max_iter=1000, random_state=SEED)),
    ])
    rf_pipe = Pipeline([
        ("prep", make_preprocessor(numeric_cols, categorical_cols)),
        ("clf", RandomForestClassifier(n_estimators=200, max_depth=8, random_state=SEED)),
    ])

    log_metrics = evaluate_model("logistic_regression", log_pipe, X_train, X_test, y_train, y_test, cv)
    rf_metrics = evaluate_model("random_forest", rf_pipe, X_train, X_test, y_train, y_test, cv)

    best_pipe = rf_pipe if rf_metrics["test_roc_auc"] >= log_metrics["test_roc_auc"] else log_pipe
    best_name = rf_metrics["model"] if best_pipe is rf_pipe else log_metrics["model"]

    # Extract feature importances from best model
    ohe_names = (
        best_pipe.named_steps["prep"]
        .named_transformers_["cat"]
        .named_steps["ohe"]
        .get_feature_names_out(categorical_cols)
        .tolist()
    )
    all_feature_names = numeric_cols + ohe_names
    clf = best_pipe.named_steps["clf"]
    if hasattr(clf, "feature_importances_"):
        raw_imp = clf.feature_importances_
    else:
        raw_imp = np.abs(clf.coef_[0])

    top_features = sorted(
        [
            {"feature": feat, "importance": round(float(imp), 4)}
            for feat, imp in zip(all_feature_names, raw_imp)
        ],
        key=lambda item: item["importance"],
        reverse=True,
    )[:8]

    # Score full dataset for downstream analytics/app
    full_probs = best_pipe.predict_proba(X)[:, 1]
    full_preds = (full_probs >= 0.5).astype(int)
    pred_df = pd.DataFrame({
        "subscriber_id": df["subscriber_id"],
        "metro": df["metro"],
        "plan_id": df["plan_id"],
        "total_bill_inr": df["total_bill_inr"],
        "actual_churn": y,
        "predicted_churn": full_preds,
        "churn_probability": np.round(full_probs, 4),
    })
    pred_df.to_csv(OUT_DIR / "churn_predictions.csv", index=False)

    summary = {
        "currency": "INR",
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "selected_model": best_name,
        "models": {
            "logistic_regression": log_metrics,
            "random_forest": rf_metrics,
        },
        "top_features": top_features,
    }
    (OUT_DIR / "part_d_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Part D complete. Best model: {best_name} | Wrote part_d_summary.json and churn_predictions.csv")


if __name__ == "__main__":
    run_part_d()