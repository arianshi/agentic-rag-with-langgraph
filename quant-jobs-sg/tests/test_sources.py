import json
import unittest
from pathlib import Path
from unittest import mock

from quant_jobs_sg.sources import adzuna, mycareersfuture

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class MyCareersFutureTests(unittest.TestCase):
    def test_search_parses_and_pages(self):
        calls = []

        def fake_fetch(url, **kwargs):
            calls.append((url, kwargs))
            return load("mcf_page0.json")

        postings = list(mycareersfuture.search("quant developer", fetch=fake_fetch))

        # total=3 fits in one page, so exactly one request is made.
        self.assertEqual(len(calls), 1)
        self.assertIn("page=0", calls[0][0])
        self.assertEqual(calls[0][1]["body"]["search"], "quant developer")

        self.assertEqual(len(postings), 3)
        first = postings[0]
        self.assertEqual(first.source, "mycareersfuture")
        self.assertEqual(first.title, "Quantitative Developer (C++, Low Latency)")
        self.assertEqual(first.company, "Alpha Trading Pte Ltd")
        self.assertEqual(first.salary_min, 12000)
        self.assertEqual(first.salary_max, 20000)
        self.assertEqual(first.salary_period, "Monthly")
        self.assertEqual(first.employment_type, "Full Time")
        self.assertEqual(first.posted_date, "2026-07-10")
        self.assertTrue(first.url.startswith("https://www.mycareersfuture.gov.sg/job/"))

    def test_relative_job_url_is_absolutized(self):
        postings = list(
            mycareersfuture.search("x", fetch=lambda url, **kw: load("mcf_page0.json"))
        )
        intern = postings[1]
        self.assertTrue(intern.url.startswith("https://www.mycareersfuture.gov.sg/job/"))

    def test_min_salary_is_sent_in_body(self):
        captured = {}

        def fake_fetch(url, **kwargs):
            captured.update(kwargs["body"])
            return {"total": 0, "results": []}

        list(mycareersfuture.search("x", min_salary=10000, fetch=fake_fetch))
        self.assertEqual(captured["salary"], 10000)


class AdzunaTests(unittest.TestCase):
    def test_no_credentials_yields_nothing(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            postings = list(adzuna.search("quant", fetch=lambda *a, **k: {}))
        self.assertEqual(postings, [])

    def test_search_parses_results(self):
        env = {"ADZUNA_APP_ID": "id", "ADZUNA_APP_KEY": "key"}
        with mock.patch.dict("os.environ", env, clear=True):
            postings = list(
                adzuna.search("quant", fetch=lambda url, **kw: load("adzuna_page1.json"))
            )
        self.assertEqual(len(postings), 2)
        first = postings[0]
        self.assertEqual(first.source, "adzuna")
        self.assertEqual(first.company, "Alpha Trading Pte Ltd")
        self.assertEqual(first.salary_min, 180000)
        self.assertEqual(first.salary_period, "Annual")
        self.assertEqual(first.posted_date, "2026-07-09")

    def test_monthly_min_salary_is_annualized(self):
        captured = {}

        def fake_fetch(url, **kwargs):
            captured["url"] = url
            return {"results": []}

        env = {"ADZUNA_APP_ID": "id", "ADZUNA_APP_KEY": "key"}
        with mock.patch.dict("os.environ", env, clear=True):
            list(adzuna.search("quant", min_salary=10000, fetch=fake_fetch))
        self.assertIn("salary_min=120000", captured["url"])


if __name__ == "__main__":
    unittest.main()
