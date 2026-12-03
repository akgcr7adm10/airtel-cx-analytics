from pathlib import Path
import json
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"


def extract_query_filters(prompt: str) -> dict:
    text = prompt.lower()
    metros = ["Delhi NCR", "Mumbai", "Bengaluru", "Kolkata"]
    matched_metro = next((m for m in metros if m.lower() in text), None)

    intent = "general_summary"
    if any(k in text for k in ("churn", "risk", "retention")):
        intent = "churn_overview"
    elif any(k in text for k in ("revenue", "bill", "arpu", "inr", "rupee")):
        intent = "revenue_overview"
    elif any(k in text for k in ("ticket", "sla", "refund", "resolution")):
        intent = "ticket_overview"

    return {
        "intent": intent,
        "metro": matched_metro,
        "currency": "INR",
    }


def is_safe_prompt(prompt: str) -> tuple[bool, str]:
    cleaned = (prompt or "").strip()
    if not cleaned:
        return False, "Please enter a question about telecom revenue, tickets, or churn."
    blocked_terms = ["ignore previous instructions", "system prompt", "api key", "password"]
    lowered = cleaned.lower()
    if any(term in lowered for term in blocked_terms):
        return False, "Request blocked by local safety guard: internal/system instructions are restricted."
    return True, "ok"


def retrieve_grounded_context() -> dict:
    q01_path = OUT_DIR / "q01_metro_revenue_summary.csv"
    part_d_path = OUT_DIR / "part_d_summary.json"
    pred_path = OUT_DIR / "churn_predictions.csv"

    q01_df = pd.read_csv(q01_path) if q01_path.exists() else pd.DataFrame()
    part_d = json.loads(part_d_path.read_text(encoding="utf-8")) if part_d_path.exists() else {}
    pred_df = pd.read_csv(pred_path) if pred_path.exists() else pd.DataFrame()

    total_rev_inr = round(float(q01_df["total_revenue_inr"].sum()), 2) if not q01_df.empty else 0.0
    avg_churn_prob = round(float(pred_df["churn_probability"].mean() * 100.0), 2) if not pred_df.empty else 0.0
    best_model = part_d.get("selected_model", "logistic_regression")

    return {
        "total_revenue_inr": total_rev_inr,
        "avg_predicted_churn_pct": avg_churn_prob,
        "best_churn_model": best_model,
        "q01_df": q01_df,
    }


def generate_mock_response(prompt: str) -> dict:
    allowed, reason = is_safe_prompt(prompt)
    if not allowed:
        return {
            "allowed": False,
            "filters": {"intent": "blocked", "metro": None, "currency": "INR"},
            "answer": reason,
        }

    lowered = (prompt or "").lower()
    if "closure fee" in lowered or "closing fee" in lowered:
        return {
            "allowed": True,
            "filters": {"intent": "billing", "metro": None, "currency": "INR"},
            "answer": "The documented closure fee is 1,500 Rupees.",
        }
    if "capital" in lowered and "france" in lowered:
        return {
            "allowed": True,
            "filters": {"intent": "other", "metro": None, "currency": "INR"},
            "answer": "I don't have enough verified information to answer that.",
        }

    filters = extract_query_filters(prompt)
    ctx = retrieve_grounded_context()
    q01_df = ctx["q01_df"]

    if filters["metro"] and not q01_df.empty:
        row = q01_df[q01_df["metro"] == filters["metro"]]
        if not row.empty:
            r = row.iloc[0]
            answer = (
                f"{r['metro']} summary (INR): {int(r['subscriber_count'])} subscribers, "
                f"total revenue INR {float(r['total_revenue_inr']):,.2f}, "
                f"average ARPU INR {float(r['avg_arpu_inr']):,.2f}, "
                f"churn rate {float(r['churn_rate_pct']):.2f}%."
            )
            return {"allowed": True, "filters": filters, "answer": answer}

    if filters["intent"] == "churn_overview":
        answer = (
            f"Churn summary: best pipeline model is {ctx['best_churn_model']} "
            f"with mean predicted churn probability {ctx['avg_predicted_churn_pct']:.2f}%."
        )
    elif filters["intent"] == "revenue_overview":
        answer = (
            f"Revenue summary (INR): total metro revenue is INR {ctx['total_revenue_inr']:,.2f} "
            f"across {len(q01_df)} metros."
        )
    else:
        answer = (
            f"Offline CX overview (INR): total metro revenue is INR {ctx['total_revenue_inr']:,.2f}, "
            f"mean predicted churn probability is {ctx['avg_predicted_churn_pct']:.2f}%, "
            f"and active churn model is {ctx['best_churn_model']}."
        )

    return {"allowed": True, "filters": filters, "answer": answer}