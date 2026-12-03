"""Agent orchestration: one scan, or an autonomous loop of scans.

Reliability contract:
- A scan never raises because one token is malformed or one endpoint failed;
  the failure is logged and the token is skipped (or scored with the data
  that did arrive — missing metrics score 0 and are disclosed).
- The loop catches scan-level failures, logs them, waits, and continues.
- SIGINT/SIGTERM stop the loop cleanly between scans.
"""

from __future__ import annotations

import signal
import time
import uuid
from pathlib import Path

from .coingecko import CoinGeckoAdapter
from .config import Config
from .errors import ScoutError
from .logging_util import LOGGER
from .models import ScoreResult, TokenCandidate
from .notify import compose_brief
from .report import TokenReport, write_reports
from .scoring import score_candidate
from .solana_rpc import build_verifier


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


SOURCE_NEW = "new"
SOURCE_ESTABLISHED = "established"
SOURCES = (SOURCE_NEW, SOURCE_ESTABLISHED)

SOURCE_LABELS = {
    SOURCE_NEW: "Newest Solana pools",
    SOURCE_ESTABLISHED: "Established Solana pools (megafilter screen)",
}

ESTABLISHED_NOTE = (
    "Selection: this pool passed the established-pool screen on the CoinGecko "
    "megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h "
    "volume >= $10k, pool age >= 24h. The screen selects which pools get "
    "audited; it awards no score points."
)


def run_scan(
    adapter: CoinGeckoAdapter, config: Config, source: str = SOURCE_NEW
) -> list[TokenReport]:
    scan_id = uuid.uuid4().hex[:8]
    started = time.monotonic()
    LOGGER.info(
        "scan_started",
        scan_id=scan_id,
        mode=adapter.mode_label,
        source=source,
        limit=config.max_pools_per_scan,
    )

    # Fixture mode pins the reference "now" to the fixture data's own
    # timestamp (audit round 2, D4) so fixture scores never drift with the
    # wall clock; live mode gets None and uses real time everywhere.
    reference_now = adapter.reference_now()

    if source == SOURCE_ESTABLISHED:
        pool_entries = adapter.established_pools(
            config.max_pools_per_scan,
            now=reference_now.timestamp() if reference_now is not None else None,
        )
        mega_ids = {entry.get("id") for entry in pool_entries}
    else:
        pool_entries = adapter.new_pools(config.max_pools_per_scan)
        try:
            mega = adapter.megafilter_pools()
            mega_ids = {entry.get("id") for entry in mega}
            LOGGER.info("megafilter_crosscheck", scan_id=scan_id, megafilter_pools=len(mega_ids))
        except Exception as exc:  # cross-check is additive; never block the scan
            LOGGER.warn("megafilter_failed", scan_id=scan_id, error=str(exc))
            mega_ids = set()

    # Direct Solana RPC verification layer: reported signals only. The
    # verifier never raises and never feeds the score — a failed read is
    # disclosed in the report as "unavailable", not hidden or estimated.
    verifier = build_verifier(adapter.mode_label)

    scored: list[tuple[TokenCandidate, ScoreResult]] = []
    for entry in pool_entries:
        token_label = entry.get("id", "?")
        try:
            candidate = adapter.build_candidate(entry)
            candidate.onchain = verifier.verify(candidate)
            in_mega = entry.get("id") in mega_ids
            if source == SOURCE_ESTABLISHED:
                candidate.notes.append(ESTABLISHED_NOTE)
            elif in_mega:
                candidate.notes.append(
                    "Cross-check: this pool also appears in the CoinGecko megafilter "
                    "result set for Solana (/onchain/pools/megafilter) in this scan."
                )
            LOGGER.info(
                "token_assembled",
                scan_id=scan_id,
                token=candidate.token_address,
                metrics=len(candidate.metrics),
                megafilter_match=in_mega,
            )
            scored.append((candidate, score_candidate(candidate, now=reference_now)))
        except Exception as exc:
            LOGGER.error("token_failed", scan_id=scan_id, pool=token_label, error=str(exc))

    reports = write_reports(
        scored,
        config.report_dir,
        mode_label=adapter.mode_label,
        generated_at=adapter.now_iso(),
        source_label=SOURCE_LABELS[source],
    )
    LOGGER.info(
        "scan_completed",
        scan_id=scan_id,
        source=source,
        tokens=len(reports),
        duration_s=round(time.monotonic() - started, 2),
        report_dir=str(config.report_dir),
    )
    return reports


def check_candidate(
    adapter: CoinGeckoAdapter,
    token_address: str,
    verifier=None,
) -> tuple[TokenCandidate, ScoreResult]:
    """Full pipeline for ONE token: assemble, verify on-chain, score.

    Shared by the CLI `check` command and the MCP `check_token` tool so the
    two surfaces can never drift apart. Raises ScoutError when the token
    cannot be assembled (unknown mint, no pools).
    """
    token_address = (token_address or "").strip()
    if not token_address:
        # An empty address echoed into a "not found" message reads as a
        # double space and tells the user nothing (audit round 3, R3-09).
        raise ScoutError("check requires a non-empty token address (mint or pool)")
    if verifier is None:
        verifier = build_verifier(adapter.mode_label)
    candidate = adapter.candidate_for_token(token_address)
    candidate.onchain = verifier.verify(candidate)
    score = score_candidate(candidate, now=adapter.reference_now())
    LOGGER.info(
        "token_checked",
        token=candidate.token_address,
        symbol=candidate.symbol,
        score=score.total,
        verdict=score.verdict,
    )
    return candidate, score


class _Stopper:
    def __init__(self) -> None:
        self.stop = False

    def request(self, *_args: object) -> None:
        # Signal handler: ONLY set the flag. Logging from inside a handler
        # can re-enter the stream the main thread is mid-write on (a
        # back-pressured stdout turned the handler's own log line into a
        # reentrancy error that dropped a token — audit round 3, R3-07).
        # run_loop emits "shutdown_requested" from the main thread once
        # the loop has exited.
        self.stop = True


def _notify_scan(notifier, reports: list[TokenReport], source: str, adapter) -> None:
    """Best-effort Telegram brief for one completed scan; never raises.

    The brief is sent only when the scan found something worth sending
    (compose_brief returns None otherwise). Delivery itself is already
    failure-isolated in the notifier; this wrapper also isolates brief
    composition so a notification problem can never disturb the loop.
    """
    try:
        brief = compose_brief(
            reports, source_label=SOURCE_LABELS[source], when=adapter.now_iso()
        )
        if brief is None:
            LOGGER.info("telegram_brief_skipped", reason="nothing worth sending")
            return
        notifier.send_brief(brief)
    except Exception as exc:
        LOGGER.error("telegram_brief_error", error=str(exc))


def run_loop(
    adapter: CoinGeckoAdapter,
    config: Config,
    source: str = SOURCE_NEW,
    notifier=None,
) -> None:
    stopper = _Stopper()
    signal.signal(signal.SIGINT, stopper.request)
    signal.signal(signal.SIGTERM, stopper.request)
    LOGGER.info(
        "loop_started",
        interval_s=config.interval_seconds,
        mode=adapter.mode_label,
        source=source,
        notify=notifier is not None,
    )
    while not stopper.stop:
        try:
            reports = run_scan(adapter, config, source=source)
        except Exception as exc:
            LOGGER.error("scan_failed", error=str(exc))
            reports = None
        if reports is not None and notifier is not None:
            _notify_scan(notifier, reports, source, adapter)
        for _ in range(config.interval_seconds):
            if stopper.stop:
                break
            time.sleep(1)
    if stopper.stop:
        LOGGER.info("shutdown_requested")
    LOGGER.info("loop_stopped")


def build_adapter(mode: str, config: Config, fixtures_dir: Path) -> CoinGeckoAdapter:
    from .coingecko import FixtureBackend, LiveBackend

    if mode == "live":
        return CoinGeckoAdapter(LiveBackend(config))
    return CoinGeckoAdapter(FixtureBackend(fixtures_dir))
