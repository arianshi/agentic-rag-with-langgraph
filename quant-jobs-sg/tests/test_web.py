import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from quant_jobs_sg import web
from quant_jobs_sg.models import JobPosting

FIXTURES = Path(__file__).parent / "fixtures"


def sample_postings() -> list[JobPosting]:
    return [
        JobPosting(
            source="mycareersfuture",
            source_id="1",
            title="Quantitative Developer",
            company="Alpha Trading",
            url="https://example.invalid/1",
            salary_min=12000,
            salary_max=20000,
            salary_period="Monthly",
            posted_date="2026-07-10",
            relevance=30.0,
            matched_keywords=["quant developer", "low latency"],
        )
    ]


class ServerTestCase(unittest.TestCase):
    server = None

    def start(self, **kwargs):
        self.server = web.serve("127.0.0.1", 0, **kwargs)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.server_close)
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def get(self, url: str) -> tuple[int, bytes]:
        with urllib.request.urlopen(url, timeout=10) as resp:
            return resp.status, resp.read()


class FileModeTests(ServerTestCase):
    def test_index_and_api_from_data_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "latest.json"
            data.write_text(
                json.dumps([p.to_dict() for p in sample_postings()]), encoding="utf-8"
            )
            base = self.start(data_file=data)

            status, body = self.get(base + "/")
            self.assertEqual(status, 200)
            self.assertIn(b"Quant Dev Positions", body)

            status, body = self.get(base + "/api/jobs")
            self.assertEqual(status, 200)
            payload = json.loads(body)
            self.assertEqual(payload["mode"], "file")
            self.assertEqual(payload["count"], 1)
            self.assertEqual(payload["postings"][0]["title"], "Quantitative Developer")

    def test_unknown_path_is_404(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "latest.json"
            data.write_text("[]", encoding="utf-8")
            base = self.start(data_file=data)
            try:
                self.get(base + "/etc/passwd")
            except urllib.error.HTTPError as err:
                self.assertEqual(err.code, 404)
            else:
                self.fail("expected 404")


class LiveModeTests(ServerTestCase):
    def test_live_mode_caches_between_requests(self):
        calls = []

        def fake_collect(terms, **kwargs):
            calls.append(terms)
            return sample_postings()

        with mock.patch("quant_jobs_sg.web.collect", fake_collect):
            base = self.start(ttl=3600)
            _, body1 = self.get(base + "/api/jobs")
            _, body2 = self.get(base + "/api/jobs")

        self.assertEqual(len(calls), 1)  # second request served from cache
        payload = json.loads(body2)
        self.assertEqual(payload["mode"], "live")
        self.assertEqual(payload["count"], 1)

    def test_refresh_bypasses_cache(self):
        calls = []

        def fake_collect(terms, **kwargs):
            calls.append(terms)
            return sample_postings()

        with mock.patch("quant_jobs_sg.web.collect", fake_collect):
            base = self.start(ttl=3600)
            self.get(base + "/api/jobs")
            self.get(base + "/api/jobs?refresh=1")
        self.assertEqual(len(calls), 2)

    def test_collect_failure_returns_502(self):
        def broken_collect(terms, **kwargs):
            raise RuntimeError("network down")

        with mock.patch("quant_jobs_sg.web.collect", broken_collect):
            base = self.start(ttl=3600)
            try:
                self.get(base + "/api/jobs")
            except urllib.error.HTTPError as err:
                self.assertEqual(err.code, 502)
                self.assertIn("network down", json.loads(err.read())["error"])
            else:
                self.fail("expected 502")


if __name__ == "__main__":
    unittest.main()
