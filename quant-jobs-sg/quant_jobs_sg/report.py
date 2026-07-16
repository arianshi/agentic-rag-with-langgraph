"""Render ranked postings as console text, Markdown, or JSON."""

from __future__ import annotations

import json
from datetime import date

from .models import JobPosting


def to_json(postings: list[JobPosting]) -> str:
    return json.dumps([p.to_dict() for p in postings], indent=2, ensure_ascii=False)


def to_markdown(postings: list[JobPosting], *, title: str = "Quant development positions in Singapore") -> str:
    lines = [
        f"# {title}",
        "",
        f"_Generated {date.today().isoformat()} — {len(postings)} matching postings._",
        "",
        "| # | Title | Company | Salary | Posted | Score | Source |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for i, p in enumerate(postings, 1):
        link = f"[{p.title}]({p.url})" if p.url else p.title
        lines.append(
            f"| {i} | {link} | {p.company} | {p.salary_display} | "
            f"{p.posted_date or 'n/a'} | {p.relevance} | {p.source} |"
        )
    lines.append("")
    return "\n".join(lines)


def to_text(postings: list[JobPosting]) -> str:
    if not postings:
        return "No matching postings found."
    lines = [f"{len(postings)} matching postings (best first):", ""]
    for i, p in enumerate(postings, 1):
        lines.append(f"{i:>3}. {p.title} — {p.company}")
        lines.append(
            f"     salary {p.salary_display} | posted {p.posted_date or 'n/a'} "
            f"| score {p.relevance} | {p.source}"
        )
        if p.url:
            lines.append(f"     {p.url}")
        lines.append("")
    return "\n".join(lines)
