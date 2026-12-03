"""Established-source tests: the megafilter screen selects, scoring is unchanged.

Fixture facts these tests rely on (fixtures/megafilter.json):
- SOLPUP pool: reserve $310k, 24h volume $620k, created 2026-11-28 -> passes
  every established floor at the fixed `now` below.
- MOONCAT pool: reserve $42k -> fails the $100k reserve floor.
The screen must never be confused with scoring: MOONCAT is excluded by
selection, not by a verdict, and SOLPUP still has to earn its PROMISING
from the same rule set new pools face.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.coingecko import (  # noqa: E402
    ESTABLISHED_MIN_RESERVE_USD,
    CoinGeckoAdapter,
    FixtureBackend,
)
from long_tail_scout.scoring import score_candidate  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
REPO = Path(__file__).resolve().parents[1]

# 2026-12-03T05:20:00Z — both fixture pools are >24h old at this instant,
# so MOONCAT's exclusion is decided by the reserve floor alone.
NOW_TS = 1796275200.0


class EstablishedScreenTests(unittest.TestCase):
    def setUp(self):
        self.adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))

    def test_screen_keeps_only_pools_clearing_every_floor(self):
        pools = self.adapter.established_pools(limit=10, now=NOW_TS)
        names = [str(e.get("attributes", {}).get("name")) for e in pools]
        self.assertEqual(names, ["SOLPUP / SOL"])

    def test_screen_floors_are_the_published_constants(self):
        # MOONCAT's $42k reserve is real market data; it is the floor, not
        # the token, that excludes it. Guard the constant against silent edits.
        self.assertEqual(ESTABLISHED_MIN_RESERVE_USD, 100_000.0)

    def test_established_candidate_provenance_names_megafilter(self):
        pools = self.adapter.established_pools(limit=10, now=NOW_TS)
        candidate = self.adapter.build_candidate(pools[0])
        reserve = candidate.metric("reserve_usd")
        self.assertIsNotNone(reserve)
        self.assertIn("megafilter", reserve.endpoint)

    def test_established_pool_faces_the_same_scoring(self):
        pools = self.adapter.established_pools(limit=10, now=NOW_TS)
        candidate = self.adapter.build_candidate(pools[0])
        result = score_candidate(candidate)
        self.assertEqual(result.verdict, "PROMISING")
        self.assertEqual(result.hard_flags, [])
        # Same seven rules as a new-pool candidate — no bonus rule, no boost.
        self.assertEqual(len(result.rules), 7)


class EstablishedCliTests(unittest.TestCase):
    def test_cli_established_scan_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(REPO / "scout.py"), "scan", "--mode", "fixture",
                 "--source", "established", "--report-dir", tmp],
                capture_output=True, text=True, cwd=REPO, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("PROMISING", proc.stdout)
            self.assertNotIn("RUGLET", proc.stdout)
            index = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            self.assertIn("Established Solana pools", index)
            solpup_md = next(Path(tmp).glob("solpup-*.md")).read_text(encoding="utf-8")
            self.assertIn("established-pool screen", solpup_md)


if __name__ == "__main__":
    unittest.main()
