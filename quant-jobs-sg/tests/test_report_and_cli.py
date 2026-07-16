import json
import unittest
from pathlib import Path
from unittest import mock

from quant_jobs_sg import cli, report
from quant_jobs_sg.models import JobPosting

FIXTURES = Path(__file__).parent / "fixtures"


def sample() -> list[JobPosting]:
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
            relevance=21.5,
        )
    ]


class ReportTests(unittest.TestCase):
    def test_json_roundtrip(self):
        data = json.loads(report.to_json(sample()))
        self.assertEqual(data[0]["title"], "Quantitative Developer")
        self.assertEqual(data[0]["salary_min"], 12000)

    def test_markdown_contains_link_and_salary(self):
        md = report.to_markdown(sample())
        self.assertIn("[Quantitative Developer](https://example.invalid/1)", md)
        self.assertIn("S$12,000-20,000/monthly", md)

    def test_text_handles_empty(self):
        self.assertIn("No matching postings", report.to_text([]))


class CliTests(unittest.TestCase):
    def test_end_to_end_with_fixture_source(self):
        mcf_data = json.loads((FIXTURES / "mcf_page0.json").read_text(encoding="utf-8"))

        def fake_fetch(url, **kwargs):
            return mcf_data

        with mock.patch("quant_jobs_sg.sources.mycareersfuture.request_json", fake_fetch), \
             mock.patch("quant_jobs_sg.http.request_json", fake_fetch):
            raw = cli.collect(
                ["quant developer"], min_salary=None, max_pages=1,
                use_adzuna=False, log=lambda m: None,
            )
        self.assertEqual(len(raw), 3)

    def test_output_file_written(self):
        import tempfile

        mcf_data = json.loads((FIXTURES / "mcf_page0.json").read_text(encoding="utf-8"))

        def fake_search(term, **kwargs):
            from quant_jobs_sg.sources.mycareersfuture import _parse_result

            yield _parse_result(mcf_data["results"][0])

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.md"
            with mock.patch("quant_jobs_sg.cli.mycareersfuture.search", fake_search):
                rc = cli.main(
                    [
                        "--term", "quant developer",
                        "--format", "markdown",
                        "--output", str(out),
                        "--no-adzuna",
                    ]
                )
            self.assertEqual(rc, 0)
            content = out.read_text(encoding="utf-8")
            self.assertIn("Quantitative Developer", content)


if __name__ == "__main__":
    unittest.main()
