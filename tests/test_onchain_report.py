"""Report tests for the on-chain verification layer: section presence,
the reported-not-scored label, and the index badge."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.coingecko import CoinGeckoAdapter, FixtureBackend  # noqa: E402
from long_tail_scout.models import OnChainVerification  # noqa: E402
from long_tail_scout.report import write_reports  # noqa: E402
from long_tail_scout.scoring import score_candidate  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GEN = "2026-12-03T00:00:00Z"


def _solpup_with(onchain):
    adapter = CoinGeckoAdapter(FixtureBackend(FIXTURES))
    candidate = None
    for entry in adapter.new_pools(limit=10):
        built = adapter.build_candidate(entry)
        if built.symbol == "SOLPUP":
            candidate = built
            break
    assert candidate is not None
    candidate.onchain = onchain
    return candidate, score_candidate(candidate)


def _available(mint):
    return OnChainVerification(
        mint_address=mint,
        available=True,
        endpoint="https://api.mainnet-beta.solana.com",
        fetched_at="2026-12-03T01:02:03Z",
        slot=476995230,
        mint_authority=None,
        freeze_authority="FreezeAuth1111111111111111111111111111",
        decimals=6,
        supply_ui=1_000_000.0,
        largest_top1_pct=12.0,
        largest_top10_pct=30.0,
        crosscheck="On-chain largest accounts hold 30.0% of supply — broadly consistent.",
    )


class OnChainReportTests(unittest.TestCase):
    def _write(self, candidate, score):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        reports = write_reports(
            [(candidate, score)], Path(tmp.name), mode_label="live", generated_at=GEN
        )
        return reports[0]

    def test_available_verification_renders_full_section(self):
        candidate, score = _solpup_with(_available("SoLPupToken1111111111111111111111111111111"))
        report = self._write(candidate, score)
        md = report.md_path.read_text(encoding="utf-8")
        self.assertIn("## On-chain verification (Solana RPC)", md)
        self.assertIn("NOT inputs to the score", md)
        self.assertIn("**Mint authority:** revoked (none)", md)
        self.assertIn("**Freeze authority:** ACTIVE", md)
        self.assertIn("slot 476995230", md)
        html_text = report.html_path.read_text(encoding="utf-8")
        self.assertIn("On-chain verification (Solana RPC)", html_text)
        self.assertIn("Reported signals only", html_text)

    def test_unavailable_verification_is_disclosed_not_hidden(self):
        oc = OnChainVerification(
            mint_address="SoLPupToken1111111111111111111111111111111",
            available=False,
            endpoint="https://api.mainnet-beta.solana.com",
            fetched_at="2026-12-03T01:02:03Z",
            error="skipped in fixture mode — offline synthetic data makes no network reads",
        )
        candidate, score = _solpup_with(oc)
        report = self._write(candidate, score)
        md = report.md_path.read_text(encoding="utf-8")
        self.assertIn("On-chain verification (Solana RPC)", md)
        self.assertIn("Unavailable for this token", md)
        self.assertIn("does not depend on this layer", md)

    def test_index_shows_onchain_badge(self):
        candidate, score = _solpup_with(_available("SoLPupToken1111111111111111111111111111111"))
        report = self._write(candidate, score)
        index = (report.html_path.parent / "index.html").read_text(encoding="utf-8")
        self.assertIn("On-chain (Solana RPC, reported only)", index)
        self.assertIn("mint revoked", index)
        self.assertIn("⚠ freeze LIVE", index)

    def test_verdict_unchanged_by_verification_layer(self):
        # The layer is reported-only: SOLPUP keeps its designed verdict/score.
        candidate, score = _solpup_with(_available("SoLPupToken1111111111111111111111111111111"))
        self.assertEqual(score.verdict, "PROMISING")
        self.assertEqual(score.total, 100.0)


if __name__ == "__main__":
    unittest.main()
