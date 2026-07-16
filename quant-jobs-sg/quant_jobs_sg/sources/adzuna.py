"""Adzuna job search source (optional, requires free API credentials).

Set ADZUNA_APP_ID and ADZUNA_APP_KEY (https://developer.adzuna.com/) to
enable this source. Searches the Singapore ("sg") country endpoint.
"""

from __future__ import annotations

import os
import urllib.parse
from typing import Any, Iterator

from ..http import request_json
from ..models import JobPosting

API_URL_TEMPLATE = "https://api.adzuna.com/v1/api/jobs/sg/search/{page}"
PAGE_SIZE = 50


def credentials() -> tuple[str, str] | None:
    app_id = os.environ.get("ADZUNA_APP_ID", "").strip()
    app_key = os.environ.get("ADZUNA_APP_KEY", "").strip()
    if app_id and app_key:
        return app_id, app_key
    return None


def _parse_result(raw: dict[str, Any]) -> JobPosting:
    company = (raw.get("company") or {}).get("display_name") or "Unknown"
    contract = raw.get("contract_time") or raw.get("contract_type")
    return JobPosting(
        source="adzuna",
        source_id=str(raw.get("id") or ""),
        title=(raw.get("title") or "").strip(),
        company=company.strip(),
        url=raw.get("redirect_url") or "",
        salary_min=int(raw["salary_min"]) if raw.get("salary_min") else None,
        salary_max=int(raw["salary_max"]) if raw.get("salary_max") else None,
        salary_period="Annual",
        employment_type=contract,
        posted_date=(raw.get("created") or "")[:10] or None,
        description=raw.get("description") or "",
    )


def search(
    term: str,
    *,
    min_salary: int | None = None,
    max_pages: int = 2,
    fetch=None,
) -> Iterator[JobPosting]:
    """Yield postings for one search term. Silently yields nothing when
    credentials are not configured."""
    if fetch is None:
        fetch = request_json
    creds = credentials()
    if creds is None:
        return
    app_id, app_key = creds
    for page in range(1, max_pages + 1):
        params: dict[str, Any] = {
            "app_id": app_id,
            "app_key": app_key,
            "what": term,
            "results_per_page": PAGE_SIZE,
            "content-type": "application/json",
        }
        if min_salary is not None:
            # Adzuna salaries are annual; CLI min salary is monthly (SG norm).
            params["salary_min"] = min_salary * 12
        url = API_URL_TEMPLATE.format(page=page) + "?" + urllib.parse.urlencode(params)
        data = fetch(url)
        results = data.get("results") or []
        for raw in results:
            posting = _parse_result(raw)
            if posting.source_id:
                yield posting
        if len(results) < PAGE_SIZE:
            return
