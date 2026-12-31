from __future__ import annotations

import os


def ai_request_timeout() -> float:
    """Return a bounded timeout for outbound model requests."""
    try:
        configured = float(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "90"))
    except ValueError:
        configured = 90.0
    return min(max(configured, 5.0), 300.0)
