"""Data model shared by the adapter, the scoring engine and the reports.

Grounding rule: every metric the agent reports is a `Metric` — a value plus
its provenance (source endpoint and fetch timestamp). A number without
provenance can never reach a report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Metric:
    value: Any
    endpoint: str  # CoinGecko API path (or fixture file) this value came from
    fetched_at: str  # ISO-8601 UTC timestamp of the fetch

    def source_label(self) -> str:
        return f"{self.endpoint} @ {self.fetched_at}"


@dataclass
class OnChainVerification:
    """Direct Solana JSON-RPC read of a token mint — REPORTED signals only.

    These facts come from the blockchain itself (not from CoinGecko) and are
    shown in reports as an independent verification layer. They are NOT
    inputs to the scoring engine: no score, rule or verdict reads this
    object. `available=False` means the read failed or was skipped; the
    reason is in `error` and the report discloses it instead of guessing.
    """

    mint_address: str
    available: bool
    endpoint: str  # Solana JSON-RPC endpoint the read came from
    fetched_at: str  # ISO-8601 UTC timestamp of the read
    slot: int | None = None  # chain slot the read was taken at
    mint_authority: str | None = None  # None (when available) = revoked
    freeze_authority: str | None = None  # None (when available) = revoked
    decimals: int | None = None
    supply_ui: float | None = None  # total supply in whole tokens
    largest_top1_pct: float | None = None  # largest account share of supply, %
    largest_top10_pct: float | None = None  # top-10 account share of supply, %
    crosscheck: str = ""  # comparison note vs the CoinGecko holder picture
    error: str = ""  # why the read is unavailable

    def mint_authority_label(self) -> str:
        if not self.available:
            return "unavailable"
        return "revoked (none)" if self.mint_authority is None else f"ACTIVE — {self.mint_authority}"

    def freeze_authority_label(self) -> str:
        if not self.available:
            return "unavailable"
        return "revoked (none)" if self.freeze_authority is None else f"ACTIVE — {self.freeze_authority}"

    def index_badge(self) -> str:
        """Compact one-line summary for the scan index."""
        if not self.available:
            return "RPC n/a"
        mint = "mint revoked" if self.mint_authority is None else "⚠ mint LIVE"
        freeze = "freeze revoked" if self.freeze_authority is None else "⚠ freeze LIVE"
        return f"{mint} · {freeze}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "mint_address": self.mint_address,
            "available": self.available,
            "endpoint": self.endpoint,
            "fetched_at": self.fetched_at,
            "slot": self.slot,
            "mint_authority": self.mint_authority,
            "mint_authority_label": self.mint_authority_label(),
            "freeze_authority": self.freeze_authority,
            "freeze_authority_label": self.freeze_authority_label(),
            "decimals": self.decimals,
            "supply_ui": self.supply_ui,
            "largest_top1_pct": self.largest_top1_pct,
            "largest_top10_pct": self.largest_top10_pct,
            "crosscheck": self.crosscheck,
            "error": self.error,
            "scored": False,  # reported signals, never score inputs
        }


@dataclass
class TokenCandidate:
    """One new Solana token/pool, normalised from CoinGecko Onchain responses."""

    token_address: str
    pool_address: str
    name: str
    symbol: str
    metrics: dict[str, Metric] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)  # cross-check findings shown in reports
    onchain: OnChainVerification | None = None  # direct Solana RPC read; reported, not scored

    def metric(self, key: str) -> Metric | None:
        return self.metrics.get(key)

    def value(self, key: str, default: Any = None) -> Any:
        metric = self.metrics.get(key)
        return metric.value if metric is not None else default


@dataclass
class RuleResult:
    rule_id: str
    title: str
    points: float
    max_points: float
    observed: str  # human-readable observed value, e.g. "top-10 holders = 22.4%"
    explanation: str  # why this score, in plain language
    sources: list[str]  # provenance labels backing the observation


@dataclass
class ScoreResult:
    total: float  # 0..100
    verdict: str  # "PROMISING" | "WATCH" | "AVOID"
    rules: list[RuleResult]
    hard_flags: list[str]  # conditions that cap the verdict regardless of points
