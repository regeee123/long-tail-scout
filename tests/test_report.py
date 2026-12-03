"""Report tests: grounding (provenance + verdict traceability) and attribution."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.coingecko import CoinGeckoAdapter, FixtureBackend  # noqa: E402
from long_tail_scout.report import write_reports  # noqa: E402
from long_tail_scout.scoring import score_candidate  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class ReportTests(unittest.TestCase):
    def setUp(self):
        adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))
        scored = [(adapter.build_candidate(e), None) for e in adapter.new_pools(limit=10)]
        scored = [(c, score_candidate(c)) for c, _ in scored]
        self.tmp = tempfile.TemporaryDirectory()
        self.reports = write_reports(
            scored, Path(self.tmp.name), mode_label="fixture", generated_at="2026-12-02T00:00:00Z"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_outputs_exist(self):
        names = {p.name for p in Path(self.tmp.name).iterdir()}
        self.assertIn("index.html", names)
        self.assertIn("watchlist.md", names)
        self.assertEqual(len([n for n in names if n.endswith(".html")]), 4)  # index + 3 tokens
        self.assertEqual(len([n for n in names if n.endswith(".md")]), 4)  # watchlist + 3 tokens

    def test_fixture_mode_is_labelled_everywhere(self):
        for path in Path(self.tmp.name).iterdir():
            text = path.read_text(encoding="utf-8")
            self.assertIn("NOT live market data", text, path.name)

    def test_reports_carry_attribution_and_provenance(self):
        for report in self.reports:
            md = report.md_path.read_text(encoding="utf-8")
            self.assertIn("CoinGecko API", md)
            self.assertIn("Data provenance", md)
            self.assertIn(report.candidate.token_address, md)
            html_text = report.html_path.read_text(encoding="utf-8")
            self.assertIn("CoinGecko API", html_text)
            self.assertIn("Scoring breakdown", html_text)

    def test_second_write_removes_stale_token_files(self):
        # A report dir is a per-scan snapshot: files from an earlier scan
        # that the new index does not list must not linger.
        subset = self.reports[:1]
        scored = [(r.candidate, r.score) for r in subset]
        write_reports(
            scored, Path(self.tmp.name), mode_label="fixture",
            generated_at="2026-12-02T01:00:00Z",
        )
        names = {p.name for p in Path(self.tmp.name).iterdir()}
        self.assertIn(subset[0].html_path.name, names)
        for stale in self.reports[1:]:
            self.assertNotIn(stale.html_path.name, names)
            self.assertNotIn(stale.md_path.name, names)
        self.assertIn("index.html", names)
        self.assertIn("watchlist.md", names)

    def test_verdicts_match_designed_fixture_outcomes(self):
        verdicts = {r.candidate.symbol: r.score.verdict for r in self.reports}
        self.assertEqual(verdicts["SOLPUP"], "PROMISING")
        self.assertEqual(verdicts["MOONCAT"], "WATCH")
        self.assertEqual(verdicts["RUGLET"], "AVOID")
        ruglet = next(r for r in self.reports if r.candidate.symbol == "RUGLET")
        md = ruglet.md_path.read_text(encoding="utf-8")
        self.assertIn("Hard flags", md)  # the verdict must be traceable to its cause


if __name__ == "__main__":
    unittest.main()
