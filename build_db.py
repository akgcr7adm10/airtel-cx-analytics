from pathlib import Path
import sqlite3
from part_b_warehouse import run_part_b


ROOT = Path(__file__).resolve().parent


def main():
    run_part_b()
    if (ROOT / "airtel_cx.db").exists():
        (ROOT / "data").mkdir(exist_ok=True)
        source = (ROOT / "airtel_cx.db").read_bytes()
        (ROOT / "data" / "care.db").write_bytes(source)


if __name__ == "__main__":
    main()
