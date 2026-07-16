"""Data model for a normalized job posting."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class JobPosting:
    """One job posting, normalized across sources."""

    source: str
    source_id: str
    title: str
    company: str
    url: str
    salary_min: int | None = None
    salary_max: int | None = None
    salary_period: str | None = None  # e.g. "Monthly", "Annual"
    employment_type: str | None = None
    posted_date: str | None = None  # ISO date string
    description: str = ""
    relevance: float = 0.0
    matched_keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def salary_display(self) -> str:
        if self.salary_min is None and self.salary_max is None:
            return "n/a"
        lo = f"{self.salary_min:,}" if self.salary_min is not None else "?"
        hi = f"{self.salary_max:,}" if self.salary_max is not None else "?"
        period = f"/{self.salary_period.lower()}" if self.salary_period else ""
        return f"S${lo}-{hi}{period}"
