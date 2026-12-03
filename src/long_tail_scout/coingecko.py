"""CoinGecko Onchain API adapter — the ONLY module that talks to CoinGecko.

Two backends behind one interface:
- LiveBackend: real HTTP via HttpClient (retry/backoff, rate limit, cache).
  Refuses to run without COINGECKO_API_KEY.
- FixtureBackend: reads JSON files from fixtures/ that are shaped like the
  documented API responses. Fixtures are SYNTHETIC OFFLINE TEST DATA, clearly
  labelled as such in every report they produce. They are never live data.

Endpoints used (CoinGecko Onchain API, network = solana):
- GET /onchain/networks/{network}/new_pools
- GET /onchain/networks/{network}/tokens/{token_address}
- GET /onchain/networks/{network}/tokens/{token_address}/top_holders
- GET /onchain/networks/{network}/pools/{pool_address}/ohlcv/hour
- GET /onchain/pools/megafilter  (Analyst-plan surface with two roles:
  cross-check for fresh pools, and discovery for the established-pool
  screen — see established_pools())

Two scan sources sample two different populations with the SAME scoring:
- "new": the newest pools (new_pools endpoint) — the riskiest slice of the
  market, minutes old, mostly pump.fun launches.
- "established": pools that pass the published established screen below,
  selected from the megafilter surface — pools with a real market and at
  least a day of survival behind them.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import time
from pathlib import Path
from typing import Any, Protocol

from .config import Config
from .errors import FixtureError, MissingApiKeyError
from .http_client import HttpClient, RateLimiter
from .logging_util import LOGGER
from .models import Metric, TokenCandidate

NETWORK = "solana"

# The established-pool screen. These are SELECTION criteria (which pools get
# audited), not scoring: a pool must clear all three floors to count as
# "established". They are deliberately independent of the scoring thresholds
# in scoring.py — passing the screen earns no points by itself.
ESTABLISHED_MIN_RESERVE_USD = 100_000.0  # six figures of pool depth = a real market
ESTABLISHED_MIN_VOLUME_H24_USD = 10_000.0  # actual trading, not a dormant pool
ESTABLISHED_MIN_AGE_HOURS = 24.0  # survived its first day; most rugs die in hours
ESTABLISHED_MAX_PAGES = 3  # megafilter pages walked to fill one scan


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _f(value: Any, default: float = 0.0) -> float:
    """Parse a numeric API field, failing closed (audit round 2, D3).

    Unparseable values AND non-finite ones (NaN / ±Inf — which float()
    happily parses from a malformed payload) become `default`, never a
    number that could reach scoring.
    """
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def _pct(value: Any) -> float | None:
    """A holder percentage as a finite, non-negative float — or None.

    NaN / negative percentages are invalid data (audit round 2, D3): the
    holder entry is dropped, and if none survive, no holder metrics are
    recorded at all — the rules then disclose the data as missing instead
    of scoring invented numbers.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _neutralize_constant(_literal: str) -> None:
    """json parse_constant hook: NaN / Infinity literals in a payload are
    neutralized to None (missing data) instead of becoming float NaN/Inf
    (audit round 2, D3 — Python's json accepts those literals by default)."""
    return None


class Backend(Protocol):
    mode_label: str

    def get(self, path: str, fixture_name: str) -> tuple[dict, str]:
        """Return (payload, source_label) for an API path or its fixture twin."""
        ...

    def now_iso(self) -> str:
        """Timestamp stamped on fetches/reports: wall clock in live mode,
        the fixture data's pinned reference time in fixture mode."""
        ...

    def reference_now(self) -> dt.datetime | None:
        """The pinned reference 'now' for scoring, or None for wall clock."""
        ...


class LiveBackend:
    mode_label = "live"

    def __init__(self, config: Config) -> None:
        if not config.api_key:
            raise MissingApiKeyError(
                "Live mode needs COINGECKO_API_KEY. Copy .env.example to .env and "
                "fill in your CoinGecko API key, or run with --mode fixture to try "
                "the agent offline on synthetic test data."
            )
        self._client = HttpClient(
            base_url=config.base_url,
            headers={
                "accept": "application/json",
                config.key_header: config.api_key,
            },
            rate_limiter=RateLimiter(rpm=int(_env_rate_limit())),
        )

    def get(self, path: str, fixture_name: str) -> tuple[dict, str]:
        payload = self._client.get_json(path)
        return payload, path

    def now_iso(self) -> str:
        return _now_iso()

    def reference_now(self) -> dt.datetime | None:
        return None


class FixtureBackend:
    mode_label = "fixture"

    def __init__(self, fixtures_dir: Path) -> None:
        self._dir = fixtures_dir
        if not self._dir.is_dir():
            raise FixtureError(f"Fixtures directory not found: {self._dir}")
        # Audit round 2, D4: fixture mode pins its clock to a fixed
        # reference timestamp carried by the fixture data itself
        # (fixtures/meta.json), so a fixture run produces byte-identical
        # reports at any wall-clock time and always matches the committed
        # sample output. Without meta.json it falls back to wall clock.
        self._reference_now: dt.datetime | None = None
        self._reference_iso: str | None = None
        meta_path = self._dir / "meta.json"
        if meta_path.is_file():
            try:
                meta = json.loads(
                    meta_path.read_text(encoding="utf-8"),
                    parse_constant=_neutralize_constant,
                )
                raw = str(meta.get("reference_now") or "")
                parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except (json.JSONDecodeError, ValueError) as exc:
                raise FixtureError(f"Malformed fixture meta {meta_path}: {exc}") from exc
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt.timezone.utc)
            self._reference_now = parsed
            self._reference_iso = raw

    def now_iso(self) -> str:
        return self._reference_iso or _now_iso()

    def reference_now(self) -> dt.datetime | None:
        return self._reference_now

    def get(self, path: str, fixture_name: str) -> tuple[dict, str]:
        file_path = self._dir / fixture_name
        if not file_path.is_file():
            raise FixtureError(f"Missing fixture file: {file_path}")
        try:
            payload = json.loads(
                file_path.read_text(encoding="utf-8"),
                parse_constant=_neutralize_constant,
            )
        except json.JSONDecodeError as exc:
            raise FixtureError(f"Malformed fixture {file_path}: {exc}") from exc
        return payload, f"fixture:{fixture_name} (synthetic offline test data)"


def _env_rate_limit() -> float:
    import os

    try:
        return float(os.environ.get("SCOUT_RATE_LIMIT_RPM") or "400")
    except ValueError:
        return 400.0


def _passes_established_screen(pool_entry: dict, now_ts: float) -> bool:
    """True when a megafilter pool entry clears every established floor.

    Missing or unparseable data fails the screen: "established" is a claim
    the data has to support, never a default.
    """
    attrs = pool_entry.get("attributes") or {}
    if _f(attrs.get("reserve_in_usd")) < ESTABLISHED_MIN_RESERVE_USD:
        return False
    volume = attrs.get("volume_usd") or {}
    if _f(volume.get("h24")) < ESTABLISHED_MIN_VOLUME_H24_USD:
        return False
    created_raw = attrs.get("pool_created_at")
    if not created_raw:
        return False
    try:
        created_dt = dt.datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
    except ValueError:
        return False
    if created_dt.tzinfo is None:
        created_dt = created_dt.replace(tzinfo=dt.timezone.utc)
    age_hours = (now_ts - created_dt.timestamp()) / 3600.0
    return age_hours >= ESTABLISHED_MIN_AGE_HOURS


class CoinGeckoAdapter:
    """Normalises CoinGecko Onchain responses into TokenCandidate objects."""

    def __init__(self, backend: Backend) -> None:
        self._backend = backend
        # Provenance label per pool entry id, registered at discovery time:
        # the live path in live mode, the fixture label in fixture mode.
        # Never mix them — a metric must name the payload it came from.
        self._pool_sources: dict[str, str] = {}

    @property
    def mode_label(self) -> str:
        return self._backend.mode_label

    def now_iso(self) -> str:
        """Fetch/report timestamp source: wall clock live, pinned in fixture mode."""
        return self._backend.now_iso()

    def reference_now(self) -> dt.datetime | None:
        """Pinned scoring 'now' in fixture mode; None (wall clock) live."""
        return self._backend.reference_now()

    def _register_sources(self, entries: list[dict], path: str, fixture_source: str) -> None:
        label = path if self.mode_label == "live" else fixture_source
        for entry in entries:
            if entry.get("id"):
                self._pool_sources[str(entry["id"])] = label

    # -- discovery ---------------------------------------------------------
    def new_pools(self, limit: int) -> list[dict]:
        """Raw pool entries from the new-pools endpoint (or its fixture)."""
        path = f"/onchain/networks/{NETWORK}/new_pools?page=1"
        payload, source = self._backend.get(path, "new_pools.json")
        entries = list(payload.get("data") or [])
        self._register_sources(entries, path, source)
        return entries[:limit]

    def megafilter_pools(self, page: int = 1) -> list[dict]:
        """One page of the Analyst-plan megafilter surface (live) / fixture twin."""
        path = f"/onchain/pools/megafilter?page={page}&networks={NETWORK}"
        payload, _ = self._backend.get(path, "megafilter.json")
        return list(payload.get("data") or [])

    def established_pools(self, limit: int, now: float | None = None) -> list[dict]:
        """Pools passing the established screen, selected from megafilter pages.

        Walks up to ESTABLISHED_MAX_PAGES megafilter pages and keeps the
        pools that clear every floor in the ESTABLISHED_* constants. The
        screen is selection only: survivors are scored by exactly the same
        rule set as brand-new pools.
        """
        now_ts = time.time() if now is None else now
        selected: list[dict] = []
        seen: set[str] = set()
        for page in range(1, ESTABLISHED_MAX_PAGES + 1):
            if len(selected) >= limit:
                break
            path = f"/onchain/pools/megafilter?page={page}&networks={NETWORK}"
            try:
                payload, source = self._backend.get(path, "megafilter.json")
            except Exception as exc:  # keep what earlier pages produced
                LOGGER.warn("megafilter_page_failed", page=page, error=str(exc))
                break
            entries = list(payload.get("data") or [])
            if not entries:
                break
            self._register_sources(entries, path, source)
            for entry in entries:
                entry_id = str(entry.get("id") or "")
                if not entry_id or entry_id in seen:
                    continue
                seen.add(entry_id)
                if _passes_established_screen(entry, now_ts):
                    selected.append(entry)
                    if len(selected) >= limit:
                        break
        LOGGER.info(
            "established_screen",
            candidates=len(seen),
            selected=len(selected),
            min_reserve_usd=ESTABLISHED_MIN_RESERVE_USD,
            min_volume_h24_usd=ESTABLISHED_MIN_VOLUME_H24_USD,
            min_age_hours=ESTABLISHED_MIN_AGE_HOURS,
        )
        return selected

    def candidate_for_token(self, token_address: str) -> TokenCandidate:
        """Assemble a candidate for ONE token (CLI `check` / MCP `check_token`).

        Accepts a mint address (audits the token's top pool) or a pool
        address (audits that pool's base token). Live mode asks CoinGecko;
        fixture mode searches the fixture pool sets — an address the
        fixtures do not contain is reported as not found, never invented.
        """
        from .errors import ScoutError

        if self.mode_label == "live":
            path = f"/onchain/networks/{NETWORK}/tokens/{token_address}/pools?page=1"
            try:
                payload, _ = self._backend.get(path, "")
                entries = list(payload.get("data") or [])
            except Exception:
                entries = []
            if entries:
                self._register_sources(entries, path, path)
                return self.build_candidate(entries[0])
            # Not a mint with pools — maybe the address IS a pool.
            pool_path = f"/onchain/networks/{NETWORK}/pools/{token_address}"
            try:
                payload, _ = self._backend.get(pool_path, "")
            except Exception as exc:
                raise ScoutError(
                    f"no pools found on CoinGecko for token {token_address}, "
                    f"and it is not a pool address either"
                ) from exc
            entry = payload.get("data")
            if not isinstance(entry, dict):
                raise ScoutError(f"no pools found on CoinGecko for token {token_address}")
            self._register_sources([entry], pool_path, pool_path)
            return self.build_candidate(entry)

        wanted = f"{NETWORK}_{token_address}"
        for entry in self.new_pools(10_000) + self.megafilter_pools():
            base_id = ((entry.get("relationships") or {}).get("base_token") or {}).get(
                "data"
            ) or {}
            attrs = entry.get("attributes") or {}
            if (
                base_id.get("id") == wanted
                or entry.get("id") == wanted
                or attrs.get("address") == token_address
            ):
                return self.build_candidate(entry)
        raise ScoutError(
            f"token {token_address} is not in the fixture pool sets "
            "(fixture mode only knows the synthetic tokens in fixtures/)"
        )

    # -- per-token assembly --------------------------------------------------
    def build_candidate(self, pool_entry: dict) -> TokenCandidate:
        attrs = pool_entry.get("attributes") or {}
        rels = pool_entry.get("relationships") or {}
        base_token_id = ((rels.get("base_token") or {}).get("data") or {}).get("id") or ""
        token_address = base_token_id.replace(f"{NETWORK}_", "") or str(attrs.get("address") or "")
        pool_address = str(attrs.get("address") or pool_entry.get("id") or "").replace(
            f"{NETWORK}_", ""
        )
        fetched = self._backend.now_iso()
        pool_endpoint = self._pool_sources.get(
            str(pool_entry.get("id") or ""),
            f"/onchain/networks/{NETWORK}/new_pools",
        )

        candidate = TokenCandidate(
            token_address=token_address,
            pool_address=pool_address,
            name=str(attrs.get("name") or "Unknown token"),
            symbol=str((attrs.get("name") or "?").split(" / ")[0]),
        )

        def put(key: str, value: Any, endpoint: str) -> None:
            candidate.metrics[key] = Metric(value=value, endpoint=endpoint, fetched_at=fetched)

        put("pool_created_at", attrs.get("pool_created_at"), pool_endpoint)
        put("reserve_usd", _f(attrs.get("reserve_in_usd")), pool_endpoint)
        volume = attrs.get("volume_usd") or {}
        put("volume_h24_usd", _f(volume.get("h24")), pool_endpoint)
        txns = (attrs.get("transactions") or {}).get("h24") or {}
        put("buys_h24", int(_f(txns.get("buys"))), pool_endpoint)
        put("sells_h24", int(_f(txns.get("sells"))), pool_endpoint)

        self._add_token_info(candidate, fetched)
        self._add_top_holders(candidate, fetched)
        self._add_ohlcv(candidate, fetched)
        return candidate

    def _add_token_info(self, candidate: TokenCandidate, fetched: str) -> None:
        endpoint = f"/onchain/networks/{NETWORK}/tokens/{candidate.token_address}"
        try:
            payload, source = self._backend.get(endpoint, f"tokens/{candidate.token_address}.json")
        except Exception as exc:  # one bad token must never kill a scan
            LOGGER.warn("token_info_failed", token=candidate.token_address, error=str(exc))
            return
        attrs = (payload.get("data") or {}).get("attributes") or {}
        if attrs.get("name"):
            candidate.name = str(attrs["name"])
        if attrs.get("symbol"):
            candidate.symbol = str(attrs["symbol"])
        label = endpoint if self.mode_label == "live" else source
        for key, api_key in (
            ("price_usd", "price_usd"),
            ("fdv_usd", "fdv_usd"),
            ("market_cap_usd", "market_cap_usd"),
            ("total_supply", "total_supply"),
        ):
            if attrs.get(api_key) is not None:
                candidate.metrics[key] = Metric(
                    value=_f(attrs.get(api_key)), endpoint=label, fetched_at=fetched
                )

    def _add_top_holders(self, candidate: TokenCandidate, fetched: str) -> None:
        endpoint = f"/onchain/networks/{NETWORK}/tokens/{candidate.token_address}/top_holders"
        try:
            payload, source = self._backend.get(endpoint, f"holders/{candidate.token_address}.json")
        except Exception as exc:
            LOGGER.warn("top_holders_failed", token=candidate.token_address, error=str(exc))
            return
        attrs = (payload.get("data") or {}).get("attributes") or {}
        holders = attrs.get("holders") or []
        percentages = sorted(
            (
                p
                for h in holders
                if isinstance(h, dict)
                if (p := _pct(h.get("percentage"))) is not None
            ),
            reverse=True,
        )
        label = endpoint if self.mode_label == "live" else source
        if percentages:
            candidate.metrics["top1_pct"] = Metric(
                value=percentages[0], endpoint=label, fetched_at=fetched
            )
            candidate.metrics["top10_pct"] = Metric(
                value=sum(percentages[:10]), endpoint=label, fetched_at=fetched
            )
            candidate.metrics["holder_count_sampled"] = Metric(
                value=len(percentages), endpoint=label, fetched_at=fetched
            )

    def _add_ohlcv(self, candidate: TokenCandidate, fetched: str) -> None:
        endpoint = (
            f"/onchain/networks/{NETWORK}/pools/{candidate.pool_address}"
            "/ohlcv/hour?aggregate=1&limit=24"
        )
        try:
            payload, source = self._backend.get(endpoint, f"ohlcv/{candidate.pool_address}.json")
        except Exception as exc:
            LOGGER.warn("ohlcv_failed", token=candidate.token_address, error=str(exc))
            return
        attrs = (payload.get("data") or {}).get("attributes") or {}
        candles = attrs.get("ohlcv_list") or []
        closes = [_f(c[4]) for c in candles if isinstance(c, list) and len(c) >= 5]
        if len(closes) >= 2 and max(closes) > 0:
            peak = max(closes)
            drawdown = (peak - closes[-1]) / peak * 100.0
            label = endpoint if self.mode_label == "live" else source
            candidate.metrics["max_drawdown_24h_pct"] = Metric(
                value=round(drawdown, 2), endpoint=label, fetched_at=fetched
            )
