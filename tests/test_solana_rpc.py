"""Solana RPC verification tests — fake transport, never the network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.models import Metric, TokenCandidate  # noqa: E402
from long_tail_scout.solana_rpc import (  # noqa: E402
    MintVerifier,
    RpcError,
    SolanaRpcClient,
    build_verifier,
)

MINT = "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN"
TS = "2026-12-03T00:00:00Z"


def _candidate(top1=None, top10=None):
    candidate = TokenCandidate(
        token_address=MINT, pool_address="Pool111", name="Test", symbol="TST"
    )
    if top1 is not None:
        candidate.metrics["top1_pct"] = Metric(top1, "/onchain/x/top_holders", TS)
    if top10 is not None:
        candidate.metrics["top10_pct"] = Metric(top10, "/onchain/x/top_holders", TS)
    return candidate


def _transport(*, mint_authority=None, freeze_authority=None, largest=None, fail=()):
    def call(method, params):
        if method in fail:
            raise RpcError(f"boom on {method}")
        if method == "getAccountInfo":
            return {
                "context": {"slot": 476995230},
                "value": {
                    "data": {
                        "parsed": {
                            "type": "mint",
                            "info": {
                                "decimals": 6,
                                "supply": "1000000000000",  # 1,000,000.0 UI
                                "mintAuthority": mint_authority,
                                "freezeAuthority": freeze_authority,
                                "isInitialized": True,
                            },
                        }
                    }
                },
            }
        if method == "getTokenLargestAccounts":
            return {"context": {"slot": 476995231}, "value": largest or []}
        raise AssertionError(method)

    return call


def _largest(*ui_amounts):
    return [
        {"address": f"Acct{i}", "amount": str(int(v)), "decimals": 0, "uiAmount": float(v)}
        for i, v in enumerate(ui_amounts)
    ]


class SolanaRpcTests(unittest.TestCase):
    def test_revoked_authorities_and_supply(self):
        client = SolanaRpcClient(transport=_transport(largest=_largest(100_000.0)))
        result = MintVerifier(client).verify(_candidate())
        self.assertTrue(result.available)
        self.assertIsNone(result.mint_authority)
        self.assertEqual(result.mint_authority_label(), "revoked (none)")
        self.assertEqual(result.freeze_authority_label(), "revoked (none)")
        self.assertEqual(result.decimals, 6)
        self.assertEqual(result.supply_ui, 1_000_000.0)
        self.assertEqual(result.slot, 476995231)  # freshest read wins
        self.assertEqual(result.largest_top1_pct, 10.0)
        self.assertEqual(result.index_badge(), "mint revoked · freeze revoked")

    def test_active_authorities_are_flagged_in_labels(self):
        client = SolanaRpcClient(
            transport=_transport(mint_authority="Auth111", freeze_authority="Frz222")
        )
        result = MintVerifier(client).verify(_candidate())
        self.assertTrue(result.available)
        self.assertIn("ACTIVE", result.mint_authority_label())
        self.assertIn("Auth111", result.mint_authority_label())
        self.assertIn("⚠ mint LIVE", result.index_badge())
        self.assertIn("⚠ freeze LIVE", result.index_badge())

    def test_crosscheck_against_coingecko_holders(self):
        # On-chain: top-1 700k/1M = 70%, top-10 = 88%. CoinGecko says 70.6/87.9.
        largest = _largest(700_000.0, *([20_000.0] * 9))
        client = SolanaRpcClient(transport=_transport(largest=largest))
        result = MintVerifier(client).verify(_candidate(top1=70.6, top10=87.9))
        self.assertEqual(result.largest_top1_pct, 70.0)
        self.assertEqual(result.largest_top10_pct, 88.0)
        self.assertIn("broadly consistent", result.crosscheck)
        self.assertIn("Δ top-10 +0.1 pts", result.crosscheck)

    def test_crosscheck_material_difference_is_called_out(self):
        largest = _largest(100_000.0)  # on-chain top-10 = 10%
        client = SolanaRpcClient(transport=_transport(largest=largest))
        result = MintVerifier(client).verify(_candidate(top1=70.6, top10=87.9))
        self.assertIn("differs materially", result.crosscheck)

    def test_rpc_failure_marks_unavailable_never_raises(self):
        client = SolanaRpcClient(transport=_transport(fail=("getAccountInfo",)))
        result = MintVerifier(client).verify(_candidate())
        self.assertFalse(result.available)
        self.assertIn("boom", result.error)

    def test_largest_accounts_failure_is_partial_not_fatal(self):
        client = SolanaRpcClient(
            transport=_transport(fail=("getTokenLargestAccounts",))
        )
        result = MintVerifier(client).verify(_candidate())
        self.assertTrue(result.available)  # mint facts still stand
        self.assertIsNone(result.largest_top10_pct)
        self.assertIn("largest-accounts read failed", result.error)
        self.assertIn("no holder cross-check", result.crosscheck)

    def test_invalid_address_is_unavailable_without_a_call(self):
        def exploding(method, params):
            raise AssertionError("transport must not be called")

        result = MintVerifier(SolanaRpcClient(transport=exploding)).verify(
            TokenCandidate(token_address="not base58!!", pool_address="p", name="X", symbol="X")
        )
        self.assertFalse(result.available)
        self.assertIn("not a plausible Solana address", result.error)

    def test_fixture_mode_verifier_skips_with_disclosure(self):
        result = build_verifier("fixture").verify(_candidate())
        self.assertFalse(result.available)
        self.assertIn("fixture mode", result.error)

    def test_largest_429_trips_circuit_breaker_for_later_mints(self):
        seen = []

        def transport(method, params):
            seen.append(method)
            if method == "getTokenLargestAccounts":
                raise RpcError("Solana RPC error: {'code': 429, 'message': 'Too many requests'}")
            return _transport()(method, params)

        verifier = MintVerifier(SolanaRpcClient(transport=transport))
        first = verifier.verify(_candidate())
        self.assertTrue(first.available)
        self.assertIn("largest-accounts read failed", first.error)
        seen.clear()
        other = TokenCandidate(
            token_address="Ai66LHZG9MCzg1WKdawwqduVAXpNDUuV8M3uyq5ppump",
            pool_address="P", name="CATE", symbol="CATE",
        )
        second = verifier.verify(other)
        self.assertTrue(second.available)
        self.assertIn("skipped", second.error)
        self.assertNotIn("getTokenLargestAccounts", seen)  # breaker held

    def test_verification_is_cached_per_mint(self):
        calls = []

        def counting(method, params):
            calls.append(method)
            return _transport()(method, params)

        verifier = MintVerifier(SolanaRpcClient(transport=counting))
        verifier.verify(_candidate())
        verifier.verify(_candidate())
        self.assertEqual(calls.count("getAccountInfo"), 1)


if __name__ == "__main__":
    unittest.main()
