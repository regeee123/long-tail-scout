"""Unit tests for the scoring engine: deterministic, hand-computed cases."""

import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.models import Metric, TokenCandidate  # noqa: E402
from long_tail_scout.scoring import (  # noqa: E402
    VERDICT_AVOID,
    VERDICT_PROMISING,
    VERDICT_WATCH,
    rule_holder_concentration,
    rule_turnover,
    score_candidate,
)

NOW = dt.datetime(2026, 12, 2, 1, 0, tzinfo=dt.timezone.utc)
EP = "/onchain/networks/solana/tokens/X/top_holders"


def candidate(**metrics: float) -> TokenCandidate:
    c = TokenCandidate(token_address="T", pool_address="P", name="Test", symbol="TST")
    for key, value in metrics.items():
        c.metrics[key] = Metric(value=value, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
    return c


def healthy() -> TokenCandidate:
    c = candidate(
        top1_pct=6.2, top10_pct=22.4, reserve_usd=310_000, fdv_usd=2_100_000,
        volume_h24_usd=620_000, buys_h24=620, sells_h24=450, max_drawdown_24h_pct=12.0,
    )
    c.metrics["pool_created_at"] = Metric(
        value="2026-11-28T10:15:00Z", endpoint=EP, fetched_at="2026-12-02T00:00:00Z"
    )
    return c


class ScoringTests(unittest.TestCase):
    def test_healthy_token_is_promising_with_full_marks(self):
        result = score_candidate(healthy(), now=NOW)
        self.assertEqual(result.verdict, VERDICT_PROMISING)
        self.assertEqual(result.total, 100.0)
        self.assertEqual(result.hard_flags, [])

    def test_concentrated_thin_token_is_avoid_with_hard_flag(self):
        c = candidate(
            top1_pct=57.0, top10_pct=87.7, reserve_usd=3_100, fdv_usd=1_400_000,
            volume_h24_usd=210_000, buys_h24=290, sells_h24=640, max_drawdown_24h_pct=82.0,
        )
        c.metrics["pool_created_at"] = Metric(
            value="2026-12-01T23:50:00Z", endpoint=EP, fetched_at="2026-12-02T00:00:00Z"
        )
        result = score_candidate(c, now=NOW)
        self.assertEqual(result.verdict, VERDICT_AVOID)
        self.assertTrue(any("Single wallet" in f for f in result.hard_flags))
        self.assertLess(result.total, 20.0)

    def test_hard_flag_caps_verdict_even_with_points(self):
        c = healthy()
        c.metrics["top1_pct"] = Metric(value=55.0, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertGreaterEqual(result.total, 70.0)  # points alone would pass
        self.assertEqual(result.verdict, VERDICT_AVOID)  # but the flag caps it

    def test_thin_reserve_below_floor_is_avoid(self):
        c = healthy()
        c.metrics["reserve_usd"] = Metric(value=1_500.0, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(result.verdict, VERDICT_AVOID)
        self.assertTrue(any("viability floor" in f for f in result.hard_flags))

    def test_missing_data_scores_zero_and_is_disclosed(self):
        result = score_candidate(candidate(), now=NOW)
        self.assertEqual(result.total, 0.0)
        self.assertEqual(result.verdict, VERDICT_AVOID)
        for rule in result.rules:
            self.assertIn("data unavailable", rule.observed)

    def test_mid_token_is_watch(self):
        c = candidate(
            top1_pct=14.5, top10_pct=49.5, reserve_usd=42_000, fdv_usd=900_000,
            volume_h24_usd=95_000, buys_h24=380, sells_h24=480, max_drawdown_24h_pct=38.0,
        )
        c.metrics["pool_created_at"] = Metric(
            value="2026-12-01T16:20:00Z", endpoint=EP, fetched_at="2026-12-02T00:00:00Z"
        )
        result = score_candidate(c, now=NOW)
        self.assertEqual(result.verdict, VERDICT_WATCH)
        self.assertGreaterEqual(result.total, 45.0)
        self.assertLess(result.total, 70.0)

    def test_concentration_rule_endpoints(self):
        full = candidate(top10_pct=20.0, top1_pct=5.0)
        zero = candidate(top10_pct=75.0, top1_pct=40.0)
        self.assertEqual(rule_holder_concentration(full).points, 25.0)
        self.assertEqual(rule_holder_concentration(zero).points, 0.0)

    def test_turnover_bands(self):
        dead = candidate(volume_h24_usd=100.0, reserve_usd=100_000.0)
        churn = candidate(volume_h24_usd=5_000_000.0, reserve_usd=100_000.0)
        self.assertLess(rule_turnover(dead).points, 5.0)
        self.assertEqual(rule_turnover(churn).points, 0.0)


if __name__ == "__main__":
    unittest.main()
