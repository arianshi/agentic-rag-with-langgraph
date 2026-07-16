"""Command-line entry point.

Usage:
    python -m quant_jobs_sg [options]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import filters, report
from .models import JobPosting
from .sources import adzuna, mycareersfuture


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quant-jobs-sg",
        description="Check quantitative development positions in Singapore.",
    )
    parser.add_argument(
        "--term",
        action="append",
        dest="terms",
        metavar="TERM",
        help="search term (repeatable; defaults to a quant-dev term set)",
    )
    parser.add_argument(
        "--min-salary",
        type=int,
        default=None,
        metavar="SGD_MONTHLY",
        help="minimum monthly salary in SGD",
    )
    parser.add_argument(
        "--min-relevance",
        type=float,
        default=2.0,
        help="minimum keyword-relevance score to keep a posting (default: 2.0)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=3,
        help="pages fetched per term per source (default: 3)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=50,
        help="maximum postings in the report (default: 50)",
    )
    parser.add_argument(
        "--format",
        choices=["text", "markdown", "json"],
        default="text",
        help="output format (default: text)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        metavar="FILE",
        help="write the report to FILE instead of stdout",
    )
    parser.add_argument(
        "--no-adzuna",
        action="store_true",
        help="skip the Adzuna source even when credentials are set",
    )
    return parser


def collect(
    terms: list[str],
    *,
    min_salary: int | None,
    max_pages: int,
    use_adzuna: bool = True,
    log=print,
) -> list[JobPosting]:
    postings: list[JobPosting] = []
    for term in terms:
        try:
            found = list(
                mycareersfuture.search(term, min_salary=min_salary, max_pages=max_pages)
            )
            log(f"  mycareersfuture '{term}': {len(found)} postings")
            postings.extend(found)
        except Exception as err:  # noqa: BLE001 - one source failing must not kill the run
            log(f"  mycareersfuture '{term}': FAILED ({err})")
        if use_adzuna and adzuna.credentials():
            try:
                found = list(adzuna.search(term, min_salary=min_salary, max_pages=max_pages))
                log(f"  adzuna '{term}': {len(found)} postings")
                postings.extend(found)
            except Exception as err:  # noqa: BLE001
                log(f"  adzuna '{term}': FAILED ({err})")
    return postings


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    terms = args.terms or filters.DEFAULT_SEARCH_TERMS

    def log(msg: str) -> None:
        print(msg, file=sys.stderr)

    log(f"Searching {len(terms)} terms across sources...")
    raw = collect(
        terms,
        min_salary=args.min_salary,
        max_pages=args.max_pages,
        use_adzuna=not args.no_adzuna,
        log=log,
    )
    ranked = filters.rank(
        raw, min_relevance=args.min_relevance, min_salary=args.min_salary
    )[: args.limit]

    if args.format == "json":
        rendered = report.to_json(ranked)
    elif args.format == "markdown":
        rendered = report.to_markdown(ranked)
    else:
        rendered = report.to_text(ranked)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
        print(f"Wrote {len(ranked)} postings to {args.output}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
