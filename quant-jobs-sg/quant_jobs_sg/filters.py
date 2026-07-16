"""Relevance scoring, filtering, and de-duplication of postings."""

from __future__ import annotations

import re

from .models import JobPosting

# Default search terms sent to each source.
DEFAULT_SEARCH_TERMS = [
    "quantitative developer",
    "quant developer",
    "quantitative engineer",
    "quantitative researcher",
    "trading systems developer",
]

# Keyword -> weight. Title matches count double.
KEYWORD_WEIGHTS: dict[str, float] = {
    "quantitative developer": 5.0,
    "quant developer": 5.0,
    "quantitative engineer": 4.0,
    "quant engineer": 4.0,
    "quantitative research": 3.0,
    "quantitative analyst": 2.5,
    "quant": 2.0,
    "algorithmic trading": 2.0,
    "algo trading": 2.0,
    "low latency": 2.0,
    "low-latency": 2.0,
    "high frequency": 2.0,
    "high-frequency": 2.0,
    "hft": 2.0,
    "market making": 1.5,
    "market data": 1.0,
    "trading system": 1.5,
    "execution": 0.5,
    "hedge fund": 1.0,
    "prop trading": 1.5,
    "proprietary trading": 1.5,
    "derivatives": 1.0,
    "fixed income": 0.5,
    "options": 0.5,
    "futures": 0.5,
    "c++": 1.5,
    "python": 0.5,
    "kdb": 1.5,
    "rust": 0.5,
    "fpga": 1.0,
}

# Postings whose title matches any of these are dropped as noise.
TITLE_EXCLUDE_PATTERNS = [
    r"\bintern(ship)?\b",
    r"\brecruit(er|ment consultant)\b",
]

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _strip_html(text: str) -> str:
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", text))


def score(posting: JobPosting) -> JobPosting:
    """Compute a relevance score in-place and return the posting."""
    title = posting.title.lower()
    body = _strip_html(posting.description).lower()
    total = 0.0
    matched: list[str] = []
    for keyword, weight in KEYWORD_WEIGHTS.items():
        hit = False
        if keyword in title:
            total += weight * 2
            hit = True
        if keyword in body:
            total += weight
            hit = True
        if hit:
            matched.append(keyword)
    posting.relevance = round(total, 2)
    posting.matched_keywords = matched
    return posting


def is_excluded(posting: JobPosting) -> bool:
    title = posting.title.lower()
    return any(re.search(pattern, title) for pattern in TITLE_EXCLUDE_PATTERNS)


def dedupe(postings: list[JobPosting]) -> list[JobPosting]:
    """Drop duplicates: same source id, or same (title, company) pair
    across sources. Keeps the first (highest-scored after sorting)."""
    seen_ids: set[tuple[str, str]] = set()
    seen_title_company: set[tuple[str, str]] = set()
    unique: list[JobPosting] = []
    for posting in postings:
        id_key = (posting.source, posting.source_id)
        tc_key = (posting.title.lower().strip(), posting.company.lower().strip())
        if id_key in seen_ids or tc_key in seen_title_company:
            continue
        seen_ids.add(id_key)
        seen_title_company.add(tc_key)
        unique.append(posting)
    return unique


def rank(
    postings: list[JobPosting],
    *,
    min_relevance: float = 2.0,
    min_salary: int | None = None,
) -> list[JobPosting]:
    """Score, filter, dedupe, and sort postings by relevance descending."""
    scored = [score(p) for p in postings if not is_excluded(p)]
    kept = []
    for p in scored:
        if p.relevance < min_relevance:
            continue
        if min_salary is not None and p.salary_max is not None and p.salary_max < min_salary:
            continue
        kept.append(p)
    kept.sort(key=lambda p: (-p.relevance, p.title))
    return dedupe(kept)
