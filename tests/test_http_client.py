"""Reliability tests: retry/backoff on 429, cache behaviour, rate limiter."""

import io
import json
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout.errors import ApiError  # noqa: E402
from long_tail_scout.http_client import HttpClient, RateLimiter  # noqa: E402


def _ok_response(payload: dict):
    body = json.dumps(payload).encode()
    resp = mock.MagicMock()
    resp.read.return_value = body
    resp.__enter__ = mock.MagicMock(return_value=resp)
    resp.__exit__ = mock.MagicMock(return_value=False)
    return resp


def _http_error(status: int, retry_after: str | None = None):
    headers = {"Retry-After": retry_after} if retry_after else {}
    return urllib.error.HTTPError(
        url="https://example.invalid", code=status, msg="err", hdrs=headers, fp=io.BytesIO(b"{}")
    )


def _client() -> HttpClient:
    return HttpClient(
        base_url="https://example.invalid",
        headers={},
        rate_limiter=RateLimiter(rpm=100_000),
        cache_ttl_seconds=60.0,
        max_attempts=4,
    )


class HttpClientTests(unittest.TestCase):
    def test_retries_on_429_then_succeeds(self):
        client = _client()
        with mock.patch.object(
            urllib.request, "urlopen",
            side_effect=[_http_error(429, "0"), _http_error(503), _ok_response({"ok": True})],
        ) as mocked, mock.patch("long_tail_scout.http_client.time.sleep", lambda s: None):
            payload = client.get_json("/x")
        self.assertEqual(payload, {"ok": True})
        self.assertEqual(mocked.call_count, 3)

    def test_non_retryable_status_raises_immediately(self):
        client = _client()
        with mock.patch.object(
            urllib.request, "urlopen", side_effect=_http_error(404)
        ) as mocked:
            with self.assertRaises(ApiError) as ctx:
                client.get_json("/missing")
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(mocked.call_count, 1)

    def test_cache_avoids_second_network_call(self):
        client = _client()
        with mock.patch.object(
            urllib.request, "urlopen", return_value=_ok_response({"n": 1})
        ) as mocked:
            first = client.get_json("/cached")
            second = client.get_json("/cached")
        self.assertEqual(first, second)
        self.assertEqual(mocked.call_count, 1)

    def test_rate_limiter_blocks_when_bucket_empty(self):
        limiter = RateLimiter(rpm=60)  # bucket holds 60, refills 1 per second
        for _ in range(60):
            limiter.acquire()  # drain the full bucket instantly
        import time

        start = time.monotonic()
        limiter.acquire()  # the 61st call must wait for a refill
        self.assertGreaterEqual(time.monotonic() - start, 0.8)


if __name__ == "__main__":
    unittest.main()
