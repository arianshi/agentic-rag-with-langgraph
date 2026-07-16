"""Built-in web UI: serves the frontend and a JSON API of ranked postings.

Usage:
    python -m quant_jobs_sg.web [--host 127.0.0.1] [--port 8765]
                                [--data FILE] [--ttl SECONDS]

By default `/api/jobs` fetches live from the configured sources and caches
the result in memory for `--ttl` seconds (be a polite client). With
`--data FILE` the server instead serves a previously saved JSON report
(from `python -m quant_jobs_sg --format json --output FILE`), which needs
no network at all.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from urllib.parse import parse_qs, urlparse

from . import filters
from .cli import collect

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
DEFAULT_TTL = 900.0  # seconds


class JobStore:
    """Provides the postings payload, either live (cached) or from a file."""

    def __init__(self, data_file: Path | None = None, ttl: float = DEFAULT_TTL):
        self.data_file = data_file
        self.ttl = ttl
        self._lock = threading.Lock()
        self._cache: dict | None = None
        self._cached_at = 0.0

    def _load_file(self) -> dict:
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        postings = raw if isinstance(raw, list) else raw.get("postings", [])
        return {
            "generated_at": datetime.fromtimestamp(
                self.data_file.stat().st_mtime, tz=timezone.utc
            ).isoformat(timespec="seconds"),
            "mode": "file",
            "count": len(postings),
            "postings": postings,
        }

    def _collect_live(self) -> dict:
        raw = collect(
            filters.DEFAULT_SEARCH_TERMS,
            min_salary=None,
            max_pages=2,
            log=lambda msg: print(msg, file=sys.stderr),
        )
        ranked = filters.rank(raw)
        return {
            "generated_at": datetime.now(tz=timezone.utc).isoformat(timespec="seconds"),
            "mode": "live",
            "count": len(ranked),
            "postings": [p.to_dict() for p in ranked],
        }

    def get(self, *, refresh: bool = False) -> dict:
        with self._lock:
            if self.data_file is not None:
                return self._load_file()
            fresh = self._cache is not None and (monotonic() - self._cached_at) < self.ttl
            if fresh and not refresh:
                return self._cache
            self._cache = self._collect_live()
            self._cached_at = monotonic()
            return self._cache


def make_handler(store: JobStore) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                page = (FRONTEND_DIR / "index.html").read_bytes()
                self._send(200, "text/html; charset=utf-8", page)
            elif parsed.path == "/api/jobs":
                refresh = parse_qs(parsed.query).get("refresh", ["0"])[0] == "1"
                try:
                    payload = store.get(refresh=refresh)
                    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    self._send(200, "application/json; charset=utf-8", body)
                except Exception as err:  # noqa: BLE001 - report to the client
                    body = json.dumps({"error": str(err)}).encode("utf-8")
                    self._send(502, "application/json; charset=utf-8", body)
            else:
                self._send(404, "text/plain; charset=utf-8", b"not found")

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            print(f"{self.address_string()} - {format % args}", file=sys.stderr)

    return Handler


def serve(
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    data_file: Path | None = None,
    ttl: float = DEFAULT_TTL,
) -> ThreadingHTTPServer:
    """Create (but do not start) the server; callers run serve_forever()."""
    store = JobStore(data_file=data_file, ttl=ttl)
    return ThreadingHTTPServer((host, port), make_handler(store))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="quant-jobs-sg-web",
        description="Serve the quant-jobs-sg website with a live JSON API.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--data",
        type=Path,
        default=None,
        metavar="FILE",
        help="serve postings from a saved JSON report instead of fetching live",
    )
    parser.add_argument(
        "--ttl",
        type=float,
        default=DEFAULT_TTL,
        help=f"seconds to cache live results (default: {DEFAULT_TTL:.0f})",
    )
    args = parser.parse_args(argv)

    server = serve(args.host, args.port, data_file=args.data, ttl=args.ttl)
    mode = f"file:{args.data}" if args.data else f"live (cache {args.ttl:.0f}s)"
    print(f"Serving quant-jobs-sg on http://{args.host}:{args.port} [{mode}]")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
