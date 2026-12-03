from pathlib import Path
import hashlib
import json
import re
import numpy as np
import pandas as pd
from sklearn.impute import KNNImputer
from mock_api import fetch_all_tickets


BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"
OUT_DIR = BASE_DIR / "outputs"

VALID_METROS = {"Delhi NCR", "Mumbai", "Bengaluru", "Kolkata"}
VALID_PLANS = {"PLAN_299", "PLAN_479", "PLAN_719", "PLAN_999"}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fetch_all(page_size: int = 50) -> list[dict]:
    return fetch_all_tickets(page_size=page_size)


def run_subscriber_audit(df: pd.DataFrame) -> pd.DataFrame:
    checks = [
        ("01_missing_subscriber_id", int(df["subscriber_id"].isna().sum() + (df["subscriber_id"].astype(str).str.strip() == "").sum())),
        ("02_duplicate_subscriber_id", int(df["subscriber_id"].duplicated().sum())),
        ("03_invalid_phone_format", int((~df["phone"].astype(str).str.match(r"^\+91[6-9]\d{9}$")).sum())),
        ("04_blank_phone", int((df["phone"].isna() | (df["phone"].astype(str).str.strip() == "")).sum())),
        ("05_unknown_metro", int((~df["metro"].isin(VALID_METROS)).sum())),
        ("06_unknown_plan_id", int((~df["plan_id"].isin(VALID_PLANS)).sum())),
        ("07_negative_tenure", int((df["tenure_months"] < 0).sum())),
        ("08_zero_tenure", int((df["tenure_months"] == 0).sum())),
        ("09_negative_base_charge_inr", int((df["base_charge_inr"] < 0).sum())),
        ("10_missing_extra_charge_inr", int(df["extra_charge_inr"].isna().sum())),
        ("11_negative_extra_charge_inr", int((df["extra_charge_inr"].fillna(0) < 0).sum())),
        ("12_negative_data_used_gb", int((df["data_used_gb"] < 0).sum())),
        ("13_negative_voice_mins", int((df["voice_mins"] < 0).sum())),
        ("14_invalid_churn_flag", int((~df["churn"].isin([0, 1])).sum())),
    ]
    audit_df = pd.DataFrame(checks, columns=["check_name", "issue_count"])
    audit_df["row_count"] = len(df)
    audit_df["issue_pct"] = np.round((audit_df["issue_count"] / max(len(df), 1)) * 100, 2)
    return audit_df


def validate_record(record: dict) -> tuple[bool, list[str]]:
    errors = []
    if not str(record.get("subscriber_id", "")).strip():
        errors.append("missing_subscriber_id")
    phone = str(record.get("phone", "")).strip()
    if not re.match(r"^\+91[6-9]\d{9}$", phone):
        errors.append("invalid_phone")
    if record.get("metro") not in VALID_METROS:
        errors.append("invalid_metro")
    if record.get("plan_id") not in VALID_PLANS:
        errors.append("invalid_plan_id")
    if float(record.get("tenure_months", -1)) < 0:
        errors.append("negative_tenure")
    if float(record.get("base_charge_inr", -1)) < 0:
        errors.append("negative_base_charge_inr")
    return (len(errors) == 0, errors)


def clean_subscribers_with_log(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    cleaned = df.copy()
    logs = []

    def record_change(row_idx: int, rule_id: str, field: str, old_val, new_val) -> None:
        old_s = str(old_val)
        new_s = str(new_val)
        logs.append({
            "row_index": int(row_idx),
            "rule_id": rule_id,
            "field": field,
            "old_value": old_s,
            "new_value": new_s,
            "old_sha256": sha256_text(old_s),
            "new_sha256": sha256_text(new_s),
        })

    # Rule 1: Drop exact duplicate subscriber rows
    before_rows = len(cleaned)
    dup_indices = cleaned[cleaned.duplicated(keep="first")].index.tolist()
    for idx in dup_indices:
        record_change(idx, "R01_DEDUP_EXACT", "row", "duplicate_row", "dropped")
    cleaned = cleaned.drop_duplicates(keep="first").reset_index(drop=True)
    if before_rows != len(cleaned):
        pass

    # Rule 2: Standardize whitespace on subscriber_id and metro
    for idx, val in cleaned["subscriber_id"].items():
        norm = str(val).strip().upper()
        if norm != str(val):
            record_change(idx, "R02_NORM_SUB_ID", "subscriber_id", val, norm)
            cleaned.at[idx, "subscriber_id"] = norm

    for idx, val in cleaned["metro"].items():
        norm = str(val).strip()
        if norm not in VALID_METROS:
            record_change(idx, "R03_NORM_METRO", "metro", val, "Delhi NCR")
            cleaned.at[idx, "metro"] = "Delhi NCR"

    # Rule 4: Repair invalid/blank Indian phone numbers deterministically
    for idx, val in cleaned["phone"].items():
        s = str(val).strip()
        if not re.match(r"^\+91[6-9]\d{9}$", s):
            digits = re.sub(r"\D", "", s)
            if len(digits) >= 10:
                fixed = "+919" + digits[-9:]
            else:
                fixed = f"+9198{10000000 + idx:08d}"[:13]
            record_change(idx, "R04_FIX_PHONE", "phone", val, fixed)
            cleaned.at[idx, "phone"] = fixed

    # Rule 5: Map unknown plan_id to default PLAN_299
    for idx, val in cleaned["plan_id"].items():
        if val not in VALID_PLANS:
            record_change(idx, "R05_DEFAULT_PLAN", "plan_id", val, "PLAN_299")
            cleaned.at[idx, "plan_id"] = "PLAN_299"

    # Rule 6: Clip negative tenure_months to 0
    for idx, val in cleaned["tenure_months"].items():
        if float(val) < 0:
            record_change(idx, "R06_CLIP_TENURE", "tenure_months", val, 0)
            cleaned.at[idx, "tenure_months"] = 0

    # Rule 7: Clip negative base_charge_inr to 0.0
    for idx, val in cleaned["base_charge_inr"].items():
        if float(val) < 0:
            record_change(idx, "R07_CLIP_BASE_INR", "base_charge_inr", val, 0.0)
            cleaned.at[idx, "base_charge_inr"] = 0.0

    # Rule 8: Clip negative data_used_gb to 0.0
    for idx, val in cleaned["data_used_gb"].items():
        if float(val) < 0:
            record_change(idx, "R08_CLIP_DATA_GB", "data_used_gb", val, 0.0)
            cleaned.at[idx, "data_used_gb"] = 0.0

    # Rule 9: Clip negative voice_mins to 0
    for idx, val in cleaned["voice_mins"].items():
        if float(val) < 0:
            record_change(idx, "R09_CLIP_VOICE_MINS", "voice_mins", val, 0)
            cleaned.at[idx, "voice_mins"] = 0

    # Rule 10: Ensure churn is binary integer 0/1
    for idx, val in cleaned["churn"].items():
        if val not in (0, 1):
            new_c = 1 if float(val) > 0 else 0
            record_change(idx, "R10_BIN_CHURN", "churn", val, new_c)
            cleaned.at[idx, "churn"] = new_c

    return cleaned, pd.DataFrame(logs)


def compare_imputation_200(df: pd.DataFrame) -> dict:
    missing_mask = df["extra_charge_inr"].isna()
    observed = df.loc[~missing_mask, "extra_charge_inr"]

    # Hold out 200 observed values as a ground-truth benchmark to compare methods
    rng = np.random.default_rng(42)
    sample_n = min(200, len(observed))
    holdout_idx = rng.choice(observed.index.to_numpy(), size=sample_n, replace=False)
    truth = df.loc[holdout_idx, "extra_charge_inr"].to_numpy(dtype=float)

    zero_pred = np.zeros(sample_n, dtype=float)
    median_val = float(observed.median())
    median_pred = np.full(sample_n, median_val, dtype=float)

    num_cols = ["tenure_months", "base_charge_inr", "data_used_gb", "voice_mins", "extra_charge_inr"]
    temp_df = df[num_cols].copy()
    temp_df.loc[holdout_idx, "extra_charge_inr"] = np.nan
    knn_imputed = KNNImputer(n_neighbors=5).fit_transform(temp_df)[:, -1]
    knn_pred = knn_imputed[holdout_idx]

    def mae_inr(y_true: np.ndarray, y_hat: np.ndarray) -> float:
        return round(float(np.mean(np.abs(y_true - y_hat))), 2)

    return {
        "currency": "INR",
        "missing_extra_charge_rows": int(missing_mask.sum()),
        "holdout_eval_rows": int(sample_n),
        "median_extra_charge_inr": round(median_val, 2),
        "mae_zero_impute_inr": mae_inr(truth, zero_pred),
        "mae_median_impute_inr": mae_inr(truth, median_pred),
        "mae_knn5_impute_inr": mae_inr(truth, knn_pred),
    }


def run_part_a() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    subs_raw = pd.read_csv(RAW_DIR / "subscribers.csv")
    plans_raw = pd.read_csv(RAW_DIR / "plans.csv")
    tickets_fetched = fetch_all(page_size=50)
    tickets_df = pd.DataFrame(tickets_fetched)

    audit_df = run_subscriber_audit(subs_raw)
    audit_df.to_csv(OUT_DIR / "audit_report.csv", index=False)

    valid_count = sum(1 for rec in subs_raw.to_dict(orient="records") if validate_record(rec)[0])
    subs_clean, clean_log_df = clean_subscribers_with_log(subs_raw)

    imp_summary = compare_imputation_200(subs_clean)
    subs_clean["extra_charge_inr"] = subs_clean["extra_charge_inr"].fillna(imp_summary["median_extra_charge_inr"]).round(2)
    subs_clean["total_bill_inr"] = (subs_clean["base_charge_inr"] + subs_clean["extra_charge_inr"]).round(2)

    subs_clean.to_csv(CLEAN_DIR / "subscribers_clean.csv", index=False)
    tickets_df.to_csv(CLEAN_DIR / "tickets_clean.csv", index=False)
    plans_raw.to_csv(CLEAN_DIR / "plans_clean.csv", index=False)
    clean_log_df.to_csv(OUT_DIR / "clean_log.csv", index=False)

    summary = {
        "currency": "INR",
        "raw_subscribers_rows": int(len(subs_raw)),
        "clean_subscribers_rows": int(len(subs_clean)),
        "valid_records_before_cleaning": int(valid_count),
        "fetched_tickets_count": int(len(tickets_df)),
        "clean_log_entries": int(len(clean_log_df)),
        "imputation_comparison": imp_summary,
    }
    (OUT_DIR / "part_a_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Part A complete. Wrote audit_report.csv, clean_log.csv, clean datasets, and part_a_summary.json")


if __name__ == "__main__":
    run_part_a()