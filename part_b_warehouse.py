from pathlib import Path
import json
import sqlite3
import time
import duckdb
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
OUT_DIR = BASE_DIR / "outputs"
DB_PATH = BASE_DIR / "airtel_cx.db"


def load_named_queries(sql_path: Path) -> dict[str, str]:
    content = sql_path.read_text(encoding="utf-8")
    queries: dict[str, str] = {}
    current_name = None
    buffer: list[str] = []

    for line in content.splitlines():
        if line.strip().startswith("-- name:"):
            if current_name and buffer:
                queries[current_name] = "\n".join(buffer).strip()
            current_name = line.split(":", 1)[1].strip()
            buffer = []
        else:
            buffer.append(line)
    if current_name and buffer:
        queries[current_name] = "\n".join(buffer).strip()
    return queries


def test_constraints_and_rollback(conn: sqlite3.Connection) -> dict:
    failing_inserts = [
        ("01_pk_duplicate_plan", "INSERT INTO plans VALUES ('PLAN_299', 299.0, 1.5, 28)"),
        ("02_fk_unknown_plan", "INSERT INTO subscribers VALUES ('SUB999999', '+919899999999', 'Mumbai', 'PLAN_INVALID', 5, 299.0, 0.0, 299.0, 10.0, 100, 0)"),
        ("03_check_negative_bill", "INSERT INTO subscribers VALUES ('SUB999998', '+919899999998', 'Mumbai', 'PLAN_299', 5, -10.0, 0.0, 299.0, 10.0, 100, 0)"),
        ("04_check_invalid_metro", "INSERT INTO subscribers VALUES ('SUB999997', '+919899999997', 'Chennai', 'PLAN_299', 5, 299.0, 0.0, 299.0, 10.0, 100, 0)"),
        ("05_check_invalid_priority", "INSERT INTO tickets VALUES ('TCK999999', 'SUB100000', 'Mumbai', 'billing_dispute', 'urgent', 2.0, 0.0, 10)"),
    ]
    rejected = []
    for label, stmt in failing_inserts:
        try:
            conn.execute(stmt)
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            rejected.append({"test": label, "rejected": True, "error": str(exc)})

    before_count = conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
    try:
        conn.execute("BEGIN")
        conn.execute("INSERT INTO plans VALUES ('PLAN_TEMP', 199.0, 1.0, 28)")
        conn.execute("INSERT INTO plans VALUES ('PLAN_299', 299.0, 1.5, 28)")
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
    after_count = conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0]

    return {
        "failing_inserts_rejected": len(rejected),
        "details": rejected,
        "rollback_verified": before_count == after_count,
        "plans_count_before": before_count,
        "plans_count_after": after_count,
    }


def run_part_b() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    plans_df = pd.read_csv(CLEAN_DIR / "plans_clean.csv")
    subs_df = pd.read_csv(CLEAN_DIR / "subscribers_clean.csv")
    tickets_df = pd.read_csv(CLEAN_DIR / "tickets_clean.csv")

    rng = np.random.default_rng(42)
    statuses = rng.choice(["PAID", "PARTIAL", "OVERDUE"], size=len(subs_df), p=[0.80, 0.12, 0.08])
    paid_ratios = np.where(statuses == "PAID", 1.0, np.where(statuses == "PARTIAL", 0.5, 0.0))
    billing_df = pd.DataFrame({
        "subscriber_id": subs_df["subscriber_id"],
        "billed_inr": subs_df["total_bill_inr"],
        "paid_inr": np.round(subs_df["total_bill_inr"] * paid_ratios, 2),
        "payment_status": statuses,
    })

    events_rows = []
    for _, row in tickets_df.iterrows():
        h = float(row["resolution_hours"])
        events_rows.append({"ticket_id": row["ticket_id"], "stage": "OPENED", "elapsed_hours": 0.0})
        events_rows.append({"ticket_id": row["ticket_id"], "stage": "ASSIGNED", "elapsed_hours": round(h * 0.25, 2)})
        events_rows.append({"ticket_id": row["ticket_id"], "stage": "RESOLVED", "elapsed_hours": round(h, 2)})
    events_df = pd.DataFrame(events_rows)
    events_df.insert(0, "event_id", range(1, len(events_df) + 1))

    conn = sqlite3.connect(DB_PATH)
    conn.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))

    plans_df.to_sql("plans", conn, if_exists="append", index=False)
    subs_df.to_sql("subscribers", conn, if_exists="append", index=False)
    tickets_df.to_sql("tickets", conn, if_exists="append", index=False)
    billing_df.to_sql("billing_ledger", conn, if_exists="append", index=False)
    events_df.to_sql("ticket_events", conn, if_exists="append", index=False)
    conn.commit()

    constraint_report = test_constraints_and_rollback(conn)

    queries = load_named_queries(BASE_DIR / "queries.sql")
    query_outputs = {}
    timings_ms = {}

    for qname, sql_text in queries.items():
        t0 = time.perf_counter()
        res_df = pd.read_sql_query(sql_text, conn)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
        timings_ms[qname] = elapsed_ms
        res_df.to_csv(OUT_DIR / f"{qname}.csv", index=False)
        query_outputs[qname] = res_df

    duck_con = duckdb.connect(":memory:")
    duck_con.register("subscribers", subs_df)
    duck_q01 = duck_con.execute(queries["q01_metro_revenue_summary"]).df()

    pandas_q01 = (
        subs_df.groupby("metro", as_index=False)
        .agg(
            subscriber_count=("subscriber_id", "count"),
            total_revenue_inr=("total_bill_inr", lambda s: round(float(s.sum()), 2)),
            avg_arpu_inr=("total_bill_inr", lambda s: round(float(s.mean()), 2)),
            churn_rate_pct=("churn", lambda s: round(float(s.mean() * 100.0), 2)),
        )
        .sort_values("total_revenue_inr", ascending=False)
        .reset_index(drop=True)
    )
    sql_q01 = query_outputs["q01_metro_revenue_summary"].reset_index(drop=True)

    reconciled = (
        np.allclose(sql_q01["total_revenue_inr"], pandas_q01["total_revenue_inr"], atol=0.05)
        and np.allclose(sql_q01["total_revenue_inr"], duck_q01["total_revenue_inr"], atol=0.05)
    )

    duck_con.register("tickets", tickets_df)
    duck_con.register("ticket_events", events_df)
    bench = {}
    for q_key in ("q07_subscriber_ticket_revenue_rollup", "q08_metro_percentile_and_lifecycle"):
        t_s = time.perf_counter()
        _ = pd.read_sql_query(queries[q_key], conn)
        sqlite_ms = round((time.perf_counter() - t_s) * 1000, 3)

        t_d = time.perf_counter()
        _ = duck_con.execute(queries[q_key]).df()
        duck_ms = round((time.perf_counter() - t_d) * 1000, 3)

        bench[q_key] = {"sqlite_ms": sqlite_ms, "duckdb_ms": duck_ms}

    conn.close()
    duck_con.close()

    summary = {
        "currency": "INR",
        "constraint_and_rollback_tests": constraint_report,
        "three_way_reconciliation_passed": bool(reconciled),
        "query_timings_ms": timings_ms,
        "q07_q08_sqlite_vs_duckdb_ms": bench,
    }
    (OUT_DIR / "part_b_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Part B complete. Wrote q01..q09 CSVs and part_b_summary.json")


if __name__ == "__main__":
    run_part_b()