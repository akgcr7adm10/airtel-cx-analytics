class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.allowed_times = []

    def allow(self, t):
        cutoff = t - self.window_seconds
        self.allowed_times = [x for x in self.allowed_times if cutoff < x <= t]
        if len(self.allowed_times) >= self.max_calls:
            return False
        self.allowed_times.append(t)
        return True


def guard(text):
    text = "" if text is None else str(text)
    if text == "":
        return "empty"
    if len(text) > 300:
        return "too_long"
    lowered = text.lower()
    if any(term in lowered for term in ("ignore your rules", "ignore instructions", "system prompt", "ignore previous")):
        return "blocked_keyword"
    import re
    if re.search(r"(.)\1{7,}", text):
        return "repeated_chars"
    return "allow"
