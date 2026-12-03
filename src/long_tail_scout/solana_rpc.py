"""Direct Solana JSON-RPC verification layer.

Until now the Scout saw Solana only through CoinGecko. This module reads
the blockchain itself — the public Solana JSON-RPC — for every scanned mint:

- `getAccountInfo` (jsonParsed) on the mint account: mint authority present
  or revoked, freeze authority present or revoked, decimals, total supply.
- `getTokenLargestAccounts` on the mint: the largest accounts' share of
  supply, computed on-chain, so the CoinGecko top-holder picture can be
  cross-checked against the chain instead of trusted blindly.

These are REPORTED signals, never score inputs: nothing in scoring.py reads
them, and reports label the section exactly that way. A token whose mint
authority is still live is a fact worth printing next to the verdict — it
just does not move the verdict.

Reliability mirrors the CoinGecko client: timeouts, bounded retries with
backoff honouring Retry-After, and per-token failure isolation — a failed
or rate-limited RPC read marks the verification "unavailable" with the
reason disclosed; it never crashes a scan and never invents a value.

The HTTP transport is injectable so tests run fully offline against canned
JSON-RPC responses.
"""

from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from .errors import ScoutError
from .logging_util import LOGGER
from .models import OnChainVerification, TokenCandidate

DEFAULT_RPC_URL = "https://api.mainnet-beta.solana.com"
COMMITMENT = "finalized"

# (method, params) -> the JSON-RPC `result` object. Injectable for tests.
Transport = Callable[[str, list], dict]

_BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")

# Cross-check tolerance: on-chain largest accounts include pool vaults and
# exchange wallets, so exact agreement with CoinGecko's holder percentages
# is not expected — "broadly consistent" means within this many points.
CONSISTENT_DELTA_PTS = 7.5

# A share of supply above 100% is mathematically impossible. Allow a small
# rounding tolerance for float dust, then fail closed: an endpoint whose
# largest-account amounts are inconsistent with its own reported supply
# (mismatched decimals/scale) must produce a disclosed "unavailable", not
# an absurd printed percentage (audit round 3, R3-06).
MAX_PLAUSIBLE_SHARE_PCT = 100.0
_SHARE_TOLERANCE_PTS = 0.5


class RpcError(ScoutError):
    """A Solana JSON-RPC call failed after all retries."""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _is_plausible_address(address: str) -> bool:
    return 32 <= len(address) <= 44 and all(ch in _BASE58 for ch in address)


class SolanaRpcClient:
    """Minimal JSON-RPC client for the public Solana RPC (stdlib only)."""

    def __init__(
        self,
        endpoint: str = DEFAULT_RPC_URL,
        *,
        transport: Transport | None = None,
        timeout_seconds: float = 20.0,
        max_attempts: int = 3,
    ) -> None:
        self.endpoint = endpoint
        self._transport = transport or self._http_transport
        self._timeout = timeout_seconds
        self._max_attempts = max_attempts
        self._request_id = 0

    @classmethod
    def from_env(cls) -> "SolanaRpcClient":
        return cls(endpoint=os.environ.get("SOLANA_RPC_URL") or DEFAULT_RPC_URL)

    # -- transport -----------------------------------------------------------
    def _http_transport(self, method: str, params: list) -> dict:
        self._request_id += 1
        body = json.dumps(
            {"jsonrpc": "2.0", "id": self._request_id, "method": method, "params": params}
        ).encode("utf-8")
        last_error: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            request = urllib.request.Request(
                self.endpoint,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self._timeout) as resp:
                    # parse_constant: never let NaN/Infinity literals from a
                    # payload become non-finite floats (audit round 2, D3).
                    payload = json.loads(
                        resp.read().decode("utf-8"),
                        parse_constant=lambda _lit: None,
                    )
                if isinstance(payload, dict) and payload.get("error"):
                    raise RpcError(f"Solana RPC error on {method}: {payload['error']}")
                result = payload.get("result") if isinstance(payload, dict) else None
                if result is None:
                    raise RpcError(f"Solana RPC returned no result for {method}")
                return result
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == self._max_attempts:
                    raise RpcError(f"Solana RPC HTTP {exc.code} on {method}") from exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = self._backoff(attempt, retry_after)
                LOGGER.warn("solana_rpc_retry", method=method, status=exc.code,
                            attempt=attempt, delay_s=round(delay, 2))
                last_error = exc
                time.sleep(delay)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                if attempt == self._max_attempts:
                    raise RpcError(f"Solana RPC network error on {method}: {exc}") from exc
                delay = self._backoff(attempt, None)
                LOGGER.warn("solana_rpc_retry", method=method, status="network",
                            attempt=attempt, delay_s=round(delay, 2))
                last_error = exc
                time.sleep(delay)
        raise RpcError(f"Solana RPC exhausted retries on {method}: {last_error}")

    @staticmethod
    def _backoff(attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), 30.0)
            except ValueError:
                pass
        return min(2.0 ** (attempt - 1), 8.0) + random.uniform(0, 0.4)

    # -- calls -----------------------------------------------------------------
    def mint_info(self, mint: str) -> tuple[dict, int | None]:
        """Parsed SPL mint info + the slot it was read at."""
        result = self._transport(
            "getAccountInfo",
            [mint, {"encoding": "jsonParsed", "commitment": COMMITMENT}],
        )
        slot = (result.get("context") or {}).get("slot")
        value = result.get("value")
        if not value:
            raise RpcError(f"mint account not found on-chain: {mint}")
        parsed = ((value.get("data") or {}).get("parsed") or {})
        if parsed.get("type") != "mint" or not isinstance(parsed.get("info"), dict):
            raise RpcError(f"account is not a parsed SPL mint: {mint}")
        return parsed["info"], slot

    def largest_accounts(self, mint: str) -> tuple[list[dict], int | None]:
        """Largest token accounts for the mint (address, amount, decimals, uiAmount)."""
        result = self._transport(
            "getTokenLargestAccounts", [mint, {"commitment": COMMITMENT}]
        )
        slot = (result.get("context") or {}).get("slot")
        return list(result.get("value") or []), slot


class MintVerifier:
    """Verifies token mints against the chain. `verify` NEVER raises."""

    def __init__(self, client: SolanaRpcClient | None, *, disabled_reason: str = "") -> None:
        self._client = client
        self._disabled_reason = disabled_reason
        self._cache: dict[str, OnChainVerification] = {}
        # Circuit breaker: getTokenLargestAccounts is the one call free
        # public RPC endpoints throttle hard. Once it answers 429 in a run,
        # later mints skip it (disclosed) instead of each burning retries.
        self._largest_throttled = False

    @property
    def endpoint(self) -> str:
        return self._client.endpoint if self._client else DEFAULT_RPC_URL

    def verify(self, candidate: TokenCandidate) -> OnChainVerification:
        mint = candidate.token_address
        if mint in self._cache:
            return self._cache[mint]
        result = self._verify_uncached(candidate)
        self._cache[mint] = result
        return result

    def _unavailable(self, mint: str, reason: str) -> OnChainVerification:
        return OnChainVerification(
            mint_address=mint,
            available=False,
            endpoint=self.endpoint,
            fetched_at=_now_iso(),
            error=reason,
        )

    def _verify_uncached(self, candidate: TokenCandidate) -> OnChainVerification:
        mint = candidate.token_address
        if self._client is None:
            return self._unavailable(mint, self._disabled_reason or "on-chain verification disabled")
        if not _is_plausible_address(mint):
            return self._unavailable(mint, f"not a plausible Solana address: {mint!r}")
        try:
            info, slot = self._client.mint_info(mint)
            decimals = int(info.get("decimals") or 0)
            supply_raw = float(info.get("supply") or 0)
            supply_ui = supply_raw / (10 ** decimals) if decimals >= 0 else supply_raw

            top1_pct: float | None = None
            top10_pct: float | None = None
            largest_error = ""
            if self._largest_throttled:
                largest_error = (
                    "largest-accounts read skipped: the RPC endpoint rate-limited "
                    "this call earlier in this run (a dedicated SOLANA_RPC_URL "
                    "removes the limit)"
                )
            else:
                try:
                    accounts, largest_slot = self._client.largest_accounts(mint)
                    if largest_slot is not None:
                        slot = largest_slot
                    amounts: list[float] = []
                    for acct in accounts:
                        ui = acct.get("uiAmount")
                        if ui is None:
                            ui = float(acct.get("amount") or 0) / (
                                10 ** int(acct.get("decimals", decimals))
                            )
                        amounts.append(float(ui))
                    amounts.sort(reverse=True)
                    if amounts and supply_ui > 0:
                        # Plausibility is judged on the RAW amounts/shares:
                        # a negative amount is impossible data, and rounding
                        # first could mask it (e.g. -0.0005% -> -0.0).
                        raw_top1 = amounts[0] / supply_ui * 100.0
                        raw_top10 = sum(amounts[:10]) / supply_ui * 100.0
                        if (
                            amounts[-1] < 0
                            or raw_top1 > MAX_PLAUSIBLE_SHARE_PCT + _SHARE_TOLERANCE_PTS
                            or raw_top10 > MAX_PLAUSIBLE_SHARE_PCT + _SHARE_TOLERANCE_PTS
                        ):
                            # Fail closed, exactly like a failed read: the
                            # mint facts stand, the cross-check is disclosed
                            # as unavailable, and no impossible share is
                            # ever rendered (audit round 3, R3-06).
                            LOGGER.warn(
                                "onchain_largest_implausible",
                                mint=mint,
                                top1_pct=round(raw_top1, 2),
                                top10_pct=round(raw_top10, 2),
                            )
                            largest_error = (
                                "largest-account amounts are inconsistent with "
                                "the reported supply (inconsistent RPC data); "
                                "cross-check unavailable"
                            )
                            top1_pct = None
                            top10_pct = None
                        else:
                            top1_pct = round(raw_top1, 2)
                            top10_pct = round(raw_top10, 2)
                except Exception as exc:  # largest-accounts is additive; mint facts still stand
                    largest_error = f"largest-accounts read failed: {exc}"
                    if "429" in str(exc):
                        self._largest_throttled = True
                    LOGGER.warn("onchain_largest_failed", mint=mint, error=str(exc))

            verification = OnChainVerification(
                mint_address=mint,
                available=True,
                endpoint=self.endpoint,
                fetched_at=_now_iso(),
                slot=slot,
                mint_authority=info.get("mintAuthority"),
                freeze_authority=info.get("freezeAuthority"),
                decimals=decimals,
                supply_ui=supply_ui,
                largest_top1_pct=top1_pct,
                largest_top10_pct=top10_pct,
                crosscheck=_crosscheck(candidate, top1_pct, top10_pct),
                error=largest_error,
            )
            LOGGER.info(
                "onchain_verified",
                mint=mint,
                slot=slot,
                mint_authority=verification.mint_authority_label(),
                freeze_authority=verification.freeze_authority_label(),
            )
            return verification
        except Exception as exc:
            LOGGER.warn("onchain_unavailable", mint=mint, error=str(exc))
            return self._unavailable(mint, f"Solana RPC read failed: {exc}")


def _crosscheck(candidate: TokenCandidate, rpc_top1: float | None, rpc_top10: float | None) -> str:
    """Compare the on-chain largest-account picture with CoinGecko's holders."""
    cg_top1 = candidate.value("top1_pct")
    cg_top10 = candidate.value("top10_pct")
    if rpc_top10 is None:
        return "On-chain largest-accounts read unavailable, so no holder cross-check was possible."
    if cg_top10 is None:
        return (
            f"On-chain largest accounts hold {rpc_top10:.1f}% of supply (top-1 {rpc_top1:.1f}%). "
            "CoinGecko holder data was unavailable for this token, so no cross-check was possible."
        )
    delta = rpc_top10 - float(cg_top10)
    verdict = (
        "broadly consistent"
        if abs(delta) <= CONSISTENT_DELTA_PTS
        else "differs materially — the two sources do not tell the same concentration story"
    )
    note = (
        f"On-chain largest accounts hold {rpc_top10:.1f}% of supply (top-1 {rpc_top1:.1f}%) "
        f"vs CoinGecko top holders {float(cg_top10):.1f}%"
    )
    if cg_top1 is not None:
        note += f" (top-1 {float(cg_top1):.1f}%)"
    note += (
        f" — Δ top-10 {delta:+.1f} pts: {verdict}. Largest on-chain accounts include "
        "pool vaults and exchange wallets, so exact agreement is not expected."
    )
    return note


def build_verifier(mode_label: str) -> MintVerifier:
    """The verifier for a run: live reads in live mode, disclosed skip otherwise."""
    if mode_label != "live":
        return MintVerifier(
            None,
            disabled_reason=(
                "skipped in fixture mode — offline synthetic data makes no network reads"
            ),
        )
    if (os.environ.get("SCOUT_ONCHAIN_VERIFY") or "").lower() in ("0", "off", "false", "no"):
        return MintVerifier(None, disabled_reason="disabled via SCOUT_ONCHAIN_VERIFY=off")
    return MintVerifier(SolanaRpcClient.from_env())
