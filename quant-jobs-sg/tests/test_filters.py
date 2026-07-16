import unittest

from quant_jobs_sg import filters
from quant_jobs_sg.models import JobPosting


def posting(**overrides) -> JobPosting:
    base = dict(
        source="mycareersfuture",
        source_id="id-1",
        title="Quantitative Developer",
        company="Alpha Trading",
        url="https://example.invalid/job/1",
        description="Low latency C++ trading systems.",
    )
    base.update(overrides)
    return JobPosting(**base)


class ScoreTests(unittest.TestCase):
    def test_title_match_counts_double(self):
        p = filters.score(posting(title="Quant Developer", description=""))
        self.assertGreaterEqual(p.relevance, 2 * filters.KEYWORD_WEIGHTS["quant developer"])
        self.assertIn("quant developer", p.matched_keywords)

    def test_html_is_stripped_before_matching(self):
        p = filters.score(
            posting(title="Engineer", description="<p>low</p><p>latency</p> work")
        )
        # "low latency" must NOT match across the stripped tag boundary as
        # "lowlatency"; stripping replaces tags with spaces so it DOES match.
        self.assertIn("low latency", p.matched_keywords)

    def test_irrelevant_posting_scores_low(self):
        p = filters.score(
            posting(title="Frontend Engineer", description="React and CSS only.")
        )
        self.assertLess(p.relevance, 2.0)


class ExclusionTests(unittest.TestCase):
    def test_interns_are_excluded(self):
        self.assertTrue(filters.is_excluded(posting(title="Quant Research Intern")))
        self.assertTrue(filters.is_excluded(posting(title="Quant Internship 2026")))
        self.assertFalse(filters.is_excluded(posting(title="Quantitative Developer")))

    def test_internal_is_not_excluded_as_intern(self):
        self.assertFalse(filters.is_excluded(posting(title="Internal Tools Quant Developer")))


class DedupeTests(unittest.TestCase):
    def test_same_title_and_company_across_sources_is_deduped(self):
        a = posting(source="mycareersfuture", source_id="1")
        b = posting(source="adzuna", source_id="2")
        self.assertEqual(len(filters.dedupe([a, b])), 1)

    def test_different_companies_are_kept(self):
        a = posting(source_id="1", company="Alpha")
        b = posting(source_id="2", company="Beta")
        self.assertEqual(len(filters.dedupe([a, b])), 2)


class RankTests(unittest.TestCase):
    def test_rank_sorts_filters_and_dedupes(self):
        strong = posting(
            source_id="1",
            title="Quantitative Developer",
            company="Alpha",
            description="HFT low latency C++",
        )
        weak = posting(
            source_id="2",
            title="Backend Engineer",
            company="Beta",
            description="CRUD APIs",
        )
        dup = posting(
            source_id="3",
            source="adzuna",
            title="Quantitative Developer",
            company="Alpha",
            description="HFT low latency C++",
        )
        intern = posting(source_id="4", title="Quant Intern", company="Gamma")

        ranked = filters.rank([weak, strong, dup, intern])
        self.assertEqual([p.source_id for p in ranked], ["1"])

    def test_min_salary_drops_underpaying_posts_but_keeps_unknown(self):
        low = posting(source_id="1", company="A", salary_max=5000)
        unknown = posting(source_id="2", company="B")
        ranked = filters.rank([low, unknown], min_salary=10000)
        self.assertEqual([p.source_id for p in ranked], ["2"])


if __name__ == "__main__":
    unittest.main()
