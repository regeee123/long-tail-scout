"""Resilient HTTP client for the CoinGecko API.

Reliability features (the agent must act reliably on its own):
- Token-bucket rate limiter, default 400 requests/minute — safely under the
  Analyst plan's 500 RPM ceiling — configurable via SCOUT_RATE_LIMIT_RPM.
- Retries with exponential backoff + jitter on 429 / 5xx / network errors,
  honouring the Retry-After header when the API sends one.
- Small in-memory TTL cache so repeated scans do not re-fetch unchanged data.
"""

from __future__ import annotations

import json
import random
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .errors import ApiError
from .logging_util import LOGGER

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _neutralize_constant(_literal: str) -> None:
    """json parse_constant hook (audit round 2, D3): Python's json accepts
    NaN / Infinity literals by default; a malformed upstream payload must
    not smuggle non-finite floats into scoring. They become None — missing
    data — at the parse boundary."""
    return None


class RateLimiter:
    """Thread-safe token bucket: capacity = rpm, refill = rpm per 60 s."""

    def __init__(self, rpm: int) -> None:
        self.rpm = max(1, rpm)
        self._tokens = float(rpm)
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                refill = (now - self._last) * (self.rpm / 60.0)
                self._tokens = min(float(self.rpm), self._tokens + refill)
                self._last = now
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return
                wait = (1.0 - self._tokens) / (self.rpm / 60.0)
            time.sleep(min(wait, 5.0))


@dataclass
class _CacheEntry:
    expires_at: float
    payload: dict


@dataclass
class HttpClient:
    base_url: str
    headers: dict[str, str]
    rate_limiter: RateLimiter
    cache_ttl_seconds: float = 60.0
    max_attempts: int = 4
    timeout_seconds: float = 20.0
    _cache: dict[str, _CacheEntry] = field(default_factory=dict)

    def get_json(self, path: str, *, use_cache: bool = True) -> dict:
        url = f"{self.base_url}{path}"
        if use_cache:
            entry = self._cache.get(url)
            if entry and entry.expires_at > time.monotonic():
                LOGGER.info("http_cache_hit", path=path)
                return entry.payload

        last_error: Exception | None = None
        for attempt in range(1, self.max_attempts + 1):
            self.rate_limiter.acquire()
            request = urllib.request.Request(url, headers=self.headers, method="GET")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_seconds) as resp:
                    payload = json.loads(
                        resp.read().decode("utf-8"), parse_constant=_neutralize_constant
                    )
                if use_cache:
                    self._cache[url] = _CacheEntry(
                        expires_at=time.monotonic() + self.cache_ttl_seconds,
                        payload=payload,
                    )
                LOGGER.info("http_ok", path=path, attempt=attempt)
                return payload
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
                if exc.code not in RETRYABLE_STATUS or attempt == self.max_attempts:
                    raise ApiError(exc.code, path, body) from exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = self._backoff(attempt, retry_after)
                LOGGER.warn(
                    "http_retry", path=path, status=exc.code, attempt=attempt, delay_s=round(delay, 2)
                )
                last_error = exc
                time.sleep(delay)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                if attempt == self.max_attempts:
                    raise ApiError(0, path, f"network error: {exc}") from exc
                delay = self._backoff(attempt, None)
                LOGGER.warn(
                    "http_retry", path=path, status="network", attempt=attempt, delay_s=round(delay, 2)
                )
                last_error = exc
                time.sleep(delay)
        raise ApiError(0, path, f"exhausted retries: {last_error}")

    @staticmethod
    def _backoff(attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                pass
        base = min(2.0 ** (attempt - 1), 30.0)
        return base + random.uniform(0, 0.5)
