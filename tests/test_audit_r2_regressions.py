"""Regression tests for the round-2 adversarial audit (AUDIT-R2.md).

Each test names the defect it locks shut:
- D1: missing top-1 holder share rendered as an invented "0.0%".
- D2: turnover missing-data disclosure naming the wrong metric.
- D3: scoring failing open on NaN / negative inputs.
- D4: fixture mode drifting with wall clock (non-reproducible samples).
- D7: zero 24h volume earning turnover points (owner decision: 0).
- D13: hard-flag text rounding $1,999.99 up to the $2,000 floor.
"""

import datetime as dt
import io
import json
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.coingecko import (  # noqa: E402
    CoinGeckoAdapter,
    FixtureBackend,
    _f,
)
from long_tail_scout.config import Config  # noqa: E402
from long_tail_scout.http_client import HttpClient, RateLimiter  # noqa: E402
from long_tail_scout.models import Metric, TokenCandidate  # noqa: E402
from long_tail_scout.scoring import (  # noqa: E402
    VERDICT_AVOID,
    VERDICT_PROMISING,
    VERDICT_WATCH,
    rule_holder_concentration,
    rule_turnover,
    score_candidate,
)

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"
EP = "/onchain/networks/solana/tokens/X/top_holders"
NAN = float("nan")
INF = float("inf")


def candidate(**metrics) -> TokenCandidate:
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


def rule(result, rule_id):
    return next(r for r in result.rules if r.rule_id == rule_id)


NOW = dt.datetime(2026, 12, 2, 1, 0, tzinfo=dt.timezone.utc)


class D1MissingTop1Tests(unittest.TestCase):
    def test_missing_top1_is_disclosed_never_zero_percent(self):
        result = rule_holder_concentration(candidate(top10_pct=20.0))
        self.assertEqual(result.points, 25.0)  # points are driven by top-10
        self.assertIn("largest wallet data unavailable", result.observed)
        self.assertNotIn("largest wallet 0.0%", result.observed)

    def test_present_top1_still_rendered(self):
        result = rule_holder_concentration(candidate(top10_pct=20.0, top1_pct=5.0))
        self.assertIn("largest wallet 5.0%", result.observed)


class D2TurnoverDisclosureTests(unittest.TestCase):
    def test_missing_reserve_names_pool_reserve(self):
        result = rule_turnover(candidate(volume_h24_usd=5_000.0))
        self.assertEqual(result.points, 0.0)
        self.assertIn("pool reserve: data unavailable", result.observed)

    def test_missing_volume_names_24h_volume(self):
        result = rule_turnover(candidate(reserve_usd=100_000.0))
        self.assertEqual(result.points, 0.0)
        self.assertIn("24h volume: data unavailable", result.observed)

    def test_zero_reserve_names_pool_reserve(self):
        result = rule_turnover(candidate(volume_h24_usd=5_000.0, reserve_usd=0.0))
        self.assertEqual(result.points, 0.0)
        self.assertIn("pool reserve: data unavailable", result.observed)


class D3SanitizationTests(unittest.TestCase):
    def test_nan_reserve_scores_missing_not_promising(self):
        c = healthy()
        c.metrics["reserve_usd"] = Metric(value=NAN, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(rule(result, "liquidity_depth").points, 0.0)
        self.assertIn("data unavailable", rule(result, "liquidity_depth").observed)
        self.assertEqual(rule(result, "liquidity_vs_valuation").points, 0.0)
        self.assertEqual(rule(result, "turnover").points, 0.0)
        # 100 - 20 (depth) - 10 (liq/FDV) - 15 (turnover) — never the old 85.0.
        self.assertEqual(result.total, 55.0)
        self.assertEqual(result.verdict, VERDICT_WATCH)

    def test_inf_reserve_is_missing(self):
        c = healthy()
        c.metrics["reserve_usd"] = Metric(value=INF, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(rule(result, "liquidity_depth").points, 0.0)
        self.assertIn("data unavailable", rule(result, "liquidity_depth").observed)

    def test_nan_top10_earns_no_holder_points(self):
        c = healthy()
        c.metrics["top10_pct"] = Metric(value=NAN, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(rule(result, "holder_concentration").points, 0.0)
        self.assertIn("data unavailable", rule(result, "holder_concentration").observed)
        self.assertEqual(result.total, 75.0)  # remaining points are real, not NaN-born

    def test_nan_top1_fires_no_flag_and_is_disclosed(self):
        c = healthy()
        c.metrics["top1_pct"] = Metric(value=NAN, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(result.hard_flags, [])
        self.assertIn("largest wallet data unavailable", rule(result, "holder_concentration").observed)

    def test_negative_top10_earns_no_holder_points(self):
        c = healthy()
        c.metrics["top10_pct"] = Metric(value=-10.0, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(rule(result, "holder_concentration").points, 0.0)
        self.assertIn("data unavailable", rule(result, "holder_concentration").observed)

    def test_nan_drawdown_scores_missing(self):
        c = healthy()
        c.metrics["max_drawdown_24h_pct"] = Metric(value=NAN, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(rule(result, "price_stability").points, 0.0)
        self.assertIn("data unavailable", rule(result, "price_stability").observed)
        self.assertEqual(result.total, 90.0)

    def test_nan_volume_names_volume_missing(self):
        c = healthy()
        c.metrics["volume_h24_usd"] = Metric(value=NAN, endpoint=EP, fetched_at="2026-12-02T00:00:00Z")
        result = score_candidate(c, now=NOW)
        self.assertEqual(rule(result, "turnover").points, 0.0)
        self.assertIn("24h volume: data unavailable", rule(result, "turnover").observed)

    def test_adapter_float_parse_fails_closed(self):
        self.assertEqual(_f(NAN), 0.0)
        self.assertEqual(_f(INF), 0.0)
        self.assertEqual(_f("not-a-number"), 0.0)
        self.assertEqual(_f(12.5), 12.5)

    def test_http_json_nan_literal_is_neutralized(self):
        client = HttpClient(
            base_url="https://example.invalid", headers={}, rate_limiter=RateLimiter(100_000)
        )

        class _Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with mock.patch.object(
            urllib.request, "urlopen", return_value=_Resp(b'{"data": NaN, "ok": 1}')
        ):
            payload = client.get_json("/x", use_cache=False)
        self.assertIsNone(payload["data"])
        self.assertEqual(payload["ok"], 1)

    def test_fixture_json_nan_literal_is_neutralized(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "weird.json").write_text('{"data": [], "x": NaN}', encoding="utf-8")
            backend = FixtureBackend(d)
            payload, _ = backend.get("/whatever", "weird.json")
        self.assertIsNone(payload["x"])


class _StubBackend:
    """Minimal backend returning canned payloads keyed by fixture name."""

    mode_label = "live"

    def __init__(self, payloads):
        self._payloads = payloads

    def get(self, path, fixture_name):
        return self._payloads.get(fixture_name, {"data": {"attributes": {}}}), path

    def now_iso(self):
        return "2026-12-03T00:00:00Z"

    def reference_now(self):
        return None


class D3AdapterAssemblyTests(unittest.TestCase):
    def test_nan_and_negative_holder_percentages_are_dropped(self):
        entry = {
            "id": "solana_TOKENADDR",
            "attributes": {
                "name": "NaNCoin / SOL",
                "address": "POOLADDR",
                "pool_created_at": "2026-12-01T00:00:00Z",
                "reserve_in_usd": 120_000,
                "volume_usd": {"h24": 50_000},
                "transactions": {"h24": {"buys": 100, "sells": 90}},
            },
            "relationships": {"base_token": {"data": {"id": "solana_TOKENADDR"}}},
        }
        holders = {
            "data": {
                "attributes": {
                    "holders": [
                        {"percentage": NAN},
                        {"percentage": -5.0},
                        {"percentage": 30.0},
                        {"percentage": 10.0},
                    ]
                }
            }
        }
        adapter = CoinGeckoAdapter(_StubBackend({"holders/TOKENADDR.json": holders}))
        c = adapter.build_candidate(entry)
        self.assertEqual(c.value("top1_pct"), 30.0)
        self.assertEqual(c.value("top10_pct"), 40.0)

    def test_nan_reserve_and_fdv_fail_closed_at_assembly(self):
        entry = {
            "id": "solana_TOKENADDR",
            "attributes": {
                "name": "NaNCoin / SOL",
                "address": "POOLADDR",
                "pool_created_at": "2026-12-01T00:00:00Z",
                "reserve_in_usd": NAN,
                "volume_usd": {"h24": 50_000},
                "transactions": {"h24": {"buys": 100, "sells": 90}},
            },
            "relationships": {"base_token": {"data": {"id": "solana_TOKENADDR"}}},
        }
        info = {"data": {"attributes": {"fdv_usd": NAN}}}
        adapter = CoinGeckoAdapter(_StubBackend({"tokens/TOKENADDR.json": info}))
        c = adapter.build_candidate(entry)
        self.assertEqual(c.value("reserve_usd"), 0.0)
        self.assertEqual(c.value("fdv_usd"), 0.0)
        result = score_candidate(c, now=NOW)
        self.assertEqual(result.verdict, VERDICT_AVOID)
        self.assertTrue(any("viability floor" in f for f in result.hard_flags))


class D7ZeroVolumeTests(unittest.TestCase):
    def test_zero_volume_earns_zero_turnover_points(self):
        result = rule_turnover(candidate(volume_h24_usd=0.0, reserve_usd=100_000.0))
        self.assertEqual(result.points, 0.0)

    def test_nonzero_near_zero_volume_keeps_two_points(self):
        result = rule_turnover(candidate(volume_h24_usd=100.0, reserve_usd=100_000.0))
        self.assertEqual(result.points, 2.0)


class D13HardFlagTextTests(unittest.TestCase):
    def test_flag_quotes_exact_reserve_not_rounded_floor(self):
        c = healthy()
        c.metrics["reserve_usd"] = Metric(
            value=1_999.99, endpoint=EP, fetched_at="2026-12-02T00:00:00Z"
        )
        result = score_candidate(c, now=NOW)
        self.assertTrue(any("$1,999.99" in f for f in result.hard_flags))
        self.assertTrue(any("below the $2,000" in f for f in result.hard_flags))


def _config(report_dir: Path) -> Config:
    return Config(
        api_key=None,
        key_kind="demo",
        base_url="https://api.coingecko.com/api/v3",
        network="solana",
        interval_seconds=900,
        report_dir=report_dir,
        max_pools_per_scan=10,
    )


def _snapshot(folder: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(folder)): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


class D4FixtureReproducibilityTests(unittest.TestCase):
    PINNED_ISO = "2026-12-03T13:42:22Z"

    def test_reference_now_comes_from_fixture_meta(self):
        backend = FixtureBackend(FIXTURES)
        self.assertEqual(
            backend.reference_now(),
            dt.datetime(2026, 12, 3, 13, 42, 22, tzinfo=dt.timezone.utc),
        )
        self.assertEqual(backend.now_iso(), self.PINNED_ISO)

    def test_fixture_scan_is_byte_identical_and_matches_committed_sample(self):
        from long_tail_scout.agent import run_scan

        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            for tmp in (t1, t2):
                adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))
                run_scan(adapter, _config(Path(tmp)), source="new")
            snap1, snap2 = _snapshot(Path(t1)), _snapshot(Path(t2))
            self.assertEqual(snap1, snap2)
            self.assertEqual(snap1, _snapshot(REPO / "docs" / "sample-output"))

    def test_fixture_established_scan_matches_committed_sample(self):
        from long_tail_scout.agent import run_scan

        with tempfile.TemporaryDirectory() as tmp:
            adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))
            run_scan(adapter, _config(Path(tmp)), source="established")
            self.assertEqual(
                _snapshot(Path(tmp)),
                _snapshot(REPO / "docs" / "sample-output-established"),
            )

    def test_fixture_scores_use_pinned_now(self):
        adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))
        entry = next(e for e in adapter.new_pools(10) if "MoonCat" in str(e))
        c = adapter.build_candidate(entry)
        result = score_candidate(c, now=adapter.reference_now())
        age_rule = rule(result, "pool_age")
        self.assertIn("45.4 hours", age_rule.observed)
        # Reports render totals at 1 dp ("55.7"); the raw total is exact.
        self.assertEqual(result.total, 55.72)


if __name__ == "__main__":
    unittest.main()
