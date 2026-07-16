"""Minimal stdlib HTTP helper with retries (no third-party runtime deps)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

USER_AGENT = "quant-jobs-sg/0.1 (+https://github.com/arianshi)"

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def request_json(
    url: str,
    *,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    retries: int = 3,
    backoff: float = 2.0,
) -> Any:
    """Perform an HTTP request and decode the JSON response.

    Retries transient failures (network errors and 429/5xx) with
    exponential backoff. Raises the last error if all attempts fail.
    """
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    all_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if payload is not None:
        all_headers["Content-Type"] = "application/json"
    if headers:
        all_headers.update(headers)

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=payload, headers=all_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            last_error = err
            if err.code not in RETRYABLE_STATUS:
                raise
        except (urllib.error.URLError, TimeoutError) as err:
            last_error = err
        if attempt < retries:
            time.sleep(backoff * (2**attempt))
    assert last_error is not None
    raise last_error
