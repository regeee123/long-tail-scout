"""Fixture-backend adapter tests: assembly, provenance, failure isolation."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.coingecko import CoinGeckoAdapter, FixtureBackend  # noqa: E402
from long_tail_scout.errors import FixtureError  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))

    def test_discovers_three_fixture_pools(self):
        pools = self.adapter.new_pools(limit=10)
        self.assertEqual(len(pools), 3)

    def test_candidate_is_fully_assembled_with_provenance(self):
        pools = self.adapter.new_pools(limit=10)
        by_symbol = {}
        for entry in pools:
            c = self.adapter.build_candidate(entry)
            by_symbol[c.symbol] = c
        self.assertEqual(set(by_symbol), {"SOLPUP", "MOONCAT", "RUGLET"})
        solpup = by_symbol["SOLPUP"]
        for key in (
            "reserve_usd", "volume_h24_usd", "top1_pct", "top10_pct",
            "fdv_usd", "max_drawdown_24h_pct", "pool_created_at",
        ):
            self.assertIn(key, solpup.metrics, key)
            metric = solpup.metrics[key]
            self.assertIn("fixture:", metric.endpoint)  # provenance says fixture, never "live"
            self.assertTrue(metric.fetched_at.endswith("Z"))

    def test_ruglet_holder_numbers_match_fixture(self):
        pools = self.adapter.new_pools(limit=10)
        ruglet = [self.adapter.build_candidate(e) for e in pools if "RugLet" in str(e)]
        self.assertEqual(len(ruglet), 1)
        self.assertAlmostEqual(ruglet[0].value("top1_pct"), 57.0)
        self.assertAlmostEqual(ruglet[0].value("top10_pct"), 87.7)

    def test_missing_fixture_dir_raises_clear_error(self):
        with self.assertRaises(FixtureError):
            FixtureBackend(Path("/nonexistent-fixtures-dir"))


if __name__ == "__main__":
    unittest.main()
