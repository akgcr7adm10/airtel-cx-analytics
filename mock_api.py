from pathlib import Path
import json
import time


RAW_TICKETS_PATH = Path(__file__).resolve().parent / "data" / "raw" / "tickets.json"


class MockAPIError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(f"[{status_code}] {message}")
        self.status_code = status_code


def _load_tickets() -> list[dict]:
    if not RAW_TICKETS_PATH.exists():
        raise FileNotFoundError(f"Missing {RAW_TICKETS_PATH}. Run generate_data.py first.")
    return json.loads(RAW_TICKETS_PATH.read_text(encoding="utf-8"))


def get_tickets_page(page: int = 1, page_size: int = 50, api_key: str = "LOCAL_MOCK_KEY", simulate_fault: bool = True) -> dict:
    if not api_key:
        raise MockAPIError(401, "Missing API key")
    if page < 1 or page_size < 1:
        raise MockAPIError(400, "Invalid pagination parameters")

    # Deterministic transient fault on page 2 first call to test retry logic cleanly
    if simulate_fault and page == 2:
        raise MockAPIError(503, "Simulated transient gateway timeout")

    all_tickets = _load_tickets()
    start = (page - 1) * page_size
    end = start + page_size
    items = all_tickets[start:end]
    return {
        "page": page,
        "page_size": page_size,
        "total": len(all_tickets),
        "has_more": end < len(all_tickets),
        "items": items,
    }


def fetch_all_tickets(page_size: int = 50, max_retries: int = 3, backoff_sec: float = 0.05) -> list[dict]:
    page = 1
    collected: list[dict] = []
    fault_triggered = False

    while True:
        attempts = 0
        while True:
            try:
                resp = get_tickets_page(
                    page=page,
                    page_size=page_size,
                    api_key="LOCAL_MOCK_KEY",
                    simulate_fault=(not fault_triggered),
                )
                break
            except MockAPIError as exc:
                attempts += 1
                if exc.status_code in (400, 401) or attempts > max_retries:
                    raise
                if exc.status_code == 503:
                    fault_triggered = True
                time.sleep(backoff_sec * attempts)

        collected.extend(resp["items"])
        if not resp["has_more"]:
            break
        page += 1

    return collected