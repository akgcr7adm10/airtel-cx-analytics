from pathlib import Path
import json
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
SEED = 42


def generate_raw_datasets(n_subscribers: int = 1200, n_tickets: int = 260) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    metros = ["Delhi NCR", "Mumbai", "Bengaluru", "Kolkata"]
    plans = [
        ("PLAN_299", 299.0, 1.5, 28),
        ("PLAN_479", 479.0, 1.5, 56),
        ("PLAN_719", 719.0, 2.0, 84),
        ("PLAN_999", 999.0, 2.5, 84),
    ]
    plans_df = pd.DataFrame(plans, columns=["plan_id", "monthly_inr", "daily_gb", "validity_days"])
    plans_df.to_csv(RAW_DIR / "plans.csv", index=False)

    sub_ids = [f"SUB{100000 + i}" for i in range(n_subscribers)]
    chosen_plans = rng.choice(plans_df["plan_id"], size=n_subscribers, p=[0.30, 0.30, 0.25, 0.15])
    chosen_metros = rng.choice(metros, size=n_subscribers)
    tenure_months = rng.integers(1, 72, size=n_subscribers)
    monthly_charge_inr = np.array([
        float(plans_df.loc[plans_df["plan_id"] == p, "monthly_inr"].iloc[0]) for p in chosen_plans
    ])
    # Inject ~200 missing/unbilled extra charges (e.g., roaming/VAS) for imputation analysis
    extra_charge_inr = np.round(rng.exponential(scale=85.0, size=n_subscribers), 2)
    missing_idx = rng.choice(n_subscribers, size=200, replace=False)
    extra_charge_inr[missing_idx] = np.nan

    # Inject realistic dirty/edge records for auditing & cleaning
    phones = [f"+9198{rng.integers(10000000, 99999999)}" for _ in range(n_subscribers)]
    phones[3] = "invalid_phone"
    phones[17] = ""
    tenure_months[9] = -2
    monthly_charge_inr[25] = -150.0

    subscribers_df = pd.DataFrame({
        "subscriber_id": sub_ids,
        "phone": phones,
        "metro": chosen_metros,
        "plan_id": chosen_plans,
        "tenure_months": tenure_months,
        "base_charge_inr": monthly_charge_inr,
        "extra_charge_inr": extra_charge_inr,
        "data_used_gb": np.round(rng.gamma(shape=2.5, scale=14.0, size=n_subscribers), 2),
        "voice_mins": rng.integers(50, 2200, size=n_subscribers),
        "churn": rng.choice([0, 1], size=n_subscribers, p=[0.82, 0.18]),
    })
    # Add 5 duplicate subscriber rows to trigger deduplication checks
    subscribers_df = pd.concat([subscribers_df, subscribers_df.iloc[:5]], ignore_index=True)
    subscribers_df.to_csv(RAW_DIR / "subscribers.csv", index=False)

    categories = ["network_drop", "billing_dispute", "sim_activation", "speed_issue", "plan_change"]
    priorities = ["low", "medium", "high", "critical"]
    tickets = []
    for idx in range(n_tickets):
        sub_row = subscribers_df.iloc[idx % n_subscribers]
        tickets.append({
            "ticket_id": f"TCK{500000 + idx}",
            "subscriber_id": sub_row["subscriber_id"],
            "metro": sub_row["metro"],
            "category": str(rng.choice(categories)),
            "priority": str(rng.choice(priorities, p=[0.35, 0.35, 0.20, 0.10])),
            "resolution_hours": round(float(rng.lognormal(mean=2.2, sigma=0.8)), 2),
            "refund_inr": round(float(rng.choice([0.0, 0.0, 0.0, 50.0, 149.0, 299.0])), 2),
            "created_day": int(rng.integers(1, 31)),
        })
    (RAW_DIR / "tickets.json").write_text(json.dumps(tickets, indent=2), encoding="utf-8")
    print(f"Generated {len(subscribers_df)} subscriber rows, {len(tickets)} tickets, and {len(plans_df)} plans in {RAW_DIR}")


if __name__ == "__main__":
    generate_raw_datasets()