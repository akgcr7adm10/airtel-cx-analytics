import pandas as pd
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"


def build_priority_queues(extractions, features, limit=25):
    df = pd.DataFrame(extractions)
    if "created_at" not in df.columns:
        df["created_at"] = ""
    urgency = {"urgent": 0, "normal": 1, "low": 2}
    risk = {"High": 0, "Medium": 1, "Low": 2}
    df["_urgency"] = df["urgency"].map(urgency).fillna(3)
    df["_risk"] = df["risk_band"].map(risk).fillna(3)
    urgency_queue = df.sort_values(["_urgency", "created_at", "ticket_id"]).head(limit)
    risk_queue = df.sort_values(["_urgency", "_risk", "created_at", "ticket_id"]).head(limit)
    return urgency_queue.drop(columns=["_urgency", "_risk"], errors="ignore"), \
           risk_queue.drop(columns=["_urgency", "_risk"], errors="ignore")
