# quant-jobs-sg

Check quantitative development positions in Singapore from the command line.

The tool queries public job APIs, scores each posting against a quant-dev
keyword profile (quant developer, low latency, HFT, algorithmic trading,
C++/kdb, …), filters out noise (interns, recruiters, irrelevant roles),
de-duplicates across sources, and renders a ranked report as text, Markdown,
or JSON.

## Sources

| Source | Coverage | Credentials |
| --- | --- | --- |
| [MyCareersFuture](https://www.mycareersfuture.gov.sg) | SG government job portal, most SG-registered employers | none |
| [Adzuna](https://developer.adzuna.com/) (optional) | Aggregated boards incl. international firms hiring in SG | free `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` |

Runtime is **stdlib-only** — no dependencies to install.

## Quick start

```bash
# From this directory (Python >= 3.10):
python -m quant_jobs_sg

# Ranked Markdown report, minimum S$12k/month:
python -m quant_jobs_sg --min-salary 12000 --format markdown --output reports/latest.md

# Custom terms, JSON for further processing:
python -m quant_jobs_sg --term "quant developer" --term "execution engineer" --format json
```

Or install it as a CLI:

```bash
pip install .
quant-jobs-sg --help
```

### Options

| Flag | Default | Meaning |
| --- | --- | --- |
| `--term TERM` | quant-dev term set | Search term, repeatable |
| `--min-salary N` | none | Minimum monthly salary (SGD); postings with unknown salary are kept |
| `--min-relevance X` | `2.0` | Minimum keyword score to keep a posting |
| `--max-pages N` | `3` | Pages fetched per term per source |
| `--limit N` | `50` | Max postings in the report |
| `--format {text,markdown,json}` | `text` | Output format |
| `--output FILE` | stdout | Write report to a file |
| `--no-adzuna` | off | Skip Adzuna even when credentials are set |

Progress logs go to stderr; the report goes to stdout, so piping is safe.

## Website

A built-in website lists all positions with client-side search, a minimum
salary filter, source filtering, and sorting (relevance, salary, newest,
company). It works in two modes:

**Live mode** — serve the site with the zero-dependency built-in server;
`/api/jobs` fetches from the sources on demand and caches results in memory
(default 15 minutes; the "Refresh data" button bypasses the cache):

```bash
python -m quant_jobs_sg.web            # http://127.0.0.1:8765
python -m quant_jobs_sg.web --port 9000 --ttl 600
```

**Static / offline mode** — serve a previously saved JSON report with no
network access at all:

```bash
python -m quant_jobs_sg --format json --output reports/latest.json  # needs network once
python -m quant_jobs_sg.web --data reports/latest.json
```

The page itself is a single self-contained file
(`quant_jobs_sg/frontend/index.html`, no build step, light/dark aware). For
static hosting such as GitHub Pages, publish that file as `index.html` next
to a `reports/latest.json` — the daily workflow below does exactly that
automatically (enable *Settings → Pages → Source: GitHub Actions* in the
split-out repository).

## How ranking works

1. Every posting is scored against `filters.KEYWORD_WEIGHTS`; a keyword in
   the **title counts double** compared to the description.
2. Titles matching exclusion patterns (interns, recruiters) are dropped.
3. Postings below `--min-relevance` or paying below `--min-salary` are
   dropped (unknown salaries are kept — many quant roles do not publish one).
4. Duplicates are removed by source id and by (title, company) across
   sources, keeping the highest-ranked copy.

Tune the keyword weights, default terms, and exclusion patterns in
`quant_jobs_sg/filters.py` to match your profile.

## Daily automated check

`.github/workflows/daily-check.yml` runs the check every weekday at 09:00
SGT and commits `reports/latest.md` plus a dated JSON snapshot. It becomes
active once this directory lives at the root of its own repository
(GitHub does not run workflows from a subdirectory). Add the two Adzuna
secrets to the repo for the optional second source.

## Extracting into a standalone repository

This project is self-contained. To split it out with history:

```bash
git subtree split --prefix=quant-jobs-sg -b quant-jobs-sg-only
# then push that branch to a fresh repository:
git push git@github.com:<you>/quant-jobs-sg.git quant-jobs-sg-only:main
```

## Tests

Offline, fixture-based, stdlib `unittest`:

```bash
python -m unittest discover -s tests -v
```

## Notes and limits

- MyCareersFuture's search API is public but undocumented; field names are
  based on the current v2 responses and parsed defensively.
- Salary periods differ per source (MCF is monthly, Adzuna annual); the
  report displays the period per posting rather than converting.
- Be a polite client: default paging is modest and requests are retried
  with backoff only on transient errors.
