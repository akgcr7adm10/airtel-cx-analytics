from pathlib import Path
import json
import hashlib
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"
OUT_DIR = BASE_DIR / "outputs"


def ensure_dirs() -> None:
    for folder in (RAW_DIR, CLEAN_DIR, OUT_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def run_part_a() -> None:
    ensure_dirs()
    # Plug in the exact data generator, ticket pagination (50/page),
    # 14 subscriber audit checks, validate_record(), 10 cleaning rules,
    # SHA-256 clean_log, and 200-charge imputation once those specs arrive.
    summary = {
        "status": "scaffold_ready",
        "currency": "INR",
        "raw_dir": str(RAW_DIR),
        "clean_dir": str(CLEAN_DIR),
        "outputs_dir": str(OUT_DIR),
    }
    (OUT_DIR / "part_a_status.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("Part A starter scaffold created. Output written to outputs/part_a_status.json")


if __name__ == "__main__":
    run_part_a()