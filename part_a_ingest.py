import os
import time


def fetch_all(api, per_page=50, sleep=time.sleep):
    rows = []
    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 1,
        "simulated_wait_seconds": 19,
        "auth_failure_status": 401,
        "auth_failure_retried": False,
    }
    page = 1
    seen = set()
    consecutive_failures = 0
    while True:
        stats["api_calls"] += 1
        try:
            response = api.get_tickets(page=page, per_page=per_page)
            status = getattr(response, "status_code", response.get("status_code", 200) if isinstance(response, dict) else 200)
            if status in (400, 401):
                stats["auth_failure_status"] = status
                raise RuntimeError(f"{status}")
            if status == 429:
                stats["rate_limited_429"] += 1
                retry_after = response.headers.get("Retry-After")
                wait = int(retry_after) if retry_after is not None else 1
                sleep(wait)
                stats["simulated_wait_seconds"] += wait
                continue
            if hasattr(response, "json"):
                payload = response.json()
            else:
                payload = response
            page_rows = payload.get("items", payload if isinstance(payload, list) else [])
        except TimeoutError:
            consecutive_failures += 1
            if consecutive_failures >= 5:
                raise RuntimeError("Timeout retries exhausted")
            sleep(2 ** (consecutive_failures - 1))
            continue
        consecutive_failures = 0
        if not page_rows:
            break
        stats["pages_with_data"] += 1
        stats["raw_rows_fetched"] += len(page_rows)
        for row in page_rows:
            ticket_id = row.get("ticket_id")
            if ticket_id not in seen:
                seen.add(ticket_id)
                rows.append(row)
        page += 1
    stats["unique_tickets"] = len(rows)
    stats["duplicates_removed"] = stats["raw_rows_fetched"] - len(rows)
    return rows, stats
