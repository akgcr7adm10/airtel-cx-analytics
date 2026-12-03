from pathlib import Path
import sqlite3


ROOT = Path(__file__).resolve().parent


def run_queries(db_path=None):
    db_path = db_path or ROOT / "data" / "care.db"
    if not db_path.exists():
        db_path = ROOT / "airtel_cx.db"
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.close()
    print(f"Opened database successfully: {db_path}")


if __name__ == "__main__":
    run_queries()
