"""MyCareersFuture (Singapore government job portal) source.

Uses the public search API that powers https://www.mycareersfuture.gov.sg.
No API key is required.
"""

from __future__ import annotations

from typing import Any, Iterator

from ..http import request_json
from ..models import JobPosting

API_URL = "https://api.mycareersfuture.gov.sg/v2/search"
JOB_URL_PREFIX = "https://www.mycareersfuture.gov.sg"
PAGE_SIZE = 100


def _parse_result(raw: dict[str, Any]) -> JobPosting:
    salary = raw.get("salary") or {}
    salary_type = (salary.get("type") or {}).get("salaryType")
    metadata = raw.get("metadata") or {}
    company = (raw.get("postedCompany") or {}).get("name") or (
        (raw.get("hiringCompany") or {}).get("name") or "Unknown"
    )
    employment_types = raw.get("employmentTypes") or []
    employment = ", ".join(
        et.get("employmentType", "") for et in employment_types if et.get("employmentType")
    ) or None

    details_url = metadata.get("jobDetailsUrl") or ""
    if details_url.startswith("/"):
        details_url = JOB_URL_PREFIX + details_url

    posted = metadata.get("newPostingDate") or metadata.get("originalPostingDate")

    return JobPosting(
        source="mycareersfuture",
        source_id=raw.get("uuid") or metadata.get("jobPostId") or "",
        title=(raw.get("title") or "").strip(),
        company=company.strip(),
        url=details_url,
        salary_min=salary.get("minimum"),
        salary_max=salary.get("maximum"),
        salary_period=salary_type,
        employment_type=employment,
        posted_date=posted,
        description=raw.get("description") or "",
    )


def search(
    term: str,
    *,
    min_salary: int | None = None,
    max_pages: int = 3,
    fetch=None,
) -> Iterator[JobPosting]:
    """Yield postings for one search term, paging until exhausted.

    ``fetch`` is injectable for testing; resolved at call time so tests can
    also patch ``request_json`` on this module.
    """
    if fetch is None:
        fetch = request_json
    for page in range(max_pages):
        body: dict[str, Any] = {"sessionId": "", "search": term}
        if min_salary is not None:
            body["salary"] = min_salary
        data = fetch(
            f"{API_URL}?limit={PAGE_SIZE}&page={page}",
            method="POST",
            body=body,
        )
        results = data.get("results") or []
        for raw in results:
            posting = _parse_result(raw)
            if posting.source_id:
                yield posting
        total = data.get("total") or 0
        if (page + 1) * PAGE_SIZE >= total or not results:
            return
