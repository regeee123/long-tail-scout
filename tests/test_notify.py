"""Telegram brief delivery tests — fake transport, never the network.

No test in this file can send a real message: every notifier is built
with an injected transport, and `build_notifier` is only exercised with
patched environments whose "token" is a synthetic string.
"""

import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout import notify  # noqa: E402
from long_tail_scout.agent import _notify_scan, build_adapter, run_scan  # noqa: E402
from long_tail_scout.config import Config  # noqa: E402
from long_tail_scout.logging_util import Logger  # noqa: E402
from long_tail_scout.models import RuleResult, ScoreResult, TokenCandidate  # noqa: E402
from long_tail_scout.notify import (  # noqa: E402
    NotifyError,
    TelegramNotifier,
    build_notifier,
    compose_brief,
)
from long_tail_scout.report import TokenReport  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"
TOKEN = "123456:FAKE-token-for-tests-only"
CHAT_ID = "-1001234567890"
WHEN = "2026-12-03T13:42:22Z"


def _report(name, symbol, total, verdict, *, hard_flags=(), observed="top-10 holders = 22.4%"):
    candidate = TokenCandidate(
        token_address=f"Mint{symbol}", pool_address="Pool", name=name, symbol=symbol
    )
    rules = [
        RuleResult(
            rule_id="holder_concentration",
            title="Holder concentration",
            points=25.0,
            max_points=25.0,
            observed=observed,
            explanation="",
            sources=[],
        )
    ]
    score = ScoreResult(
        total=total, verdict=verdict, rules=rules, hard_flags=list(hard_flags)
    )
    return TokenReport(
        candidate=candidate, score=score, md_path=Path("x.md"), html_path=Path("x.html")
    )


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


class ComposeBriefTests(unittest.TestCase):
    def test_brief_covers_every_worthwhile_category(self):
        reports = [
            _report("SolPup", "SOLPUP", 100.0, "PROMISING"),
            _report("MoonCat", "MOONCAT", 55.7, "WATCH",
                    observed="pool reserve $42,000"),
            _report("RugLet", "RUGLET", 8.3, "AVOID",
                    hard_flags=["Single wallet holds 57.0% of supply (>= 50%)"]),
            _report("DeadPool", "DEAD", 3.1, "AVOID"),
        ]
        brief = compose_brief(reports, source_label="Newest Solana pools", when=WHEN)
        self.assertIsNotNone(brief)
        self.assertIn("Newest Solana pools", brief)
        self.assertIn(WHEN, brief)
        self.assertIn("SolPup (SOLPUP) — 100.0", brief)
        self.assertIn("top-10 holders = 22.4%", brief)  # top signal carried
        self.assertIn("MoonCat (MOONCAT) — 55.7", brief)
        self.assertIn("RugLet (RUGLET) — 8.3 AVOID", brief)
        self.assertIn("Single wallet holds 57.0% of supply (>= 50%)", brief)
        # A plain AVOID with no flag is counted, never listed.
        self.assertNotIn("DeadPool", brief)
        self.assertIn("Scanned 4 · 1 PROMISING · 1 WATCH · 2 AVOID", brief)
        # Plain text only: no parse mode is used, so no Markdown escaping
        # is needed and none is faked here.
        self.assertNotIn("parse_mode", brief)

    def test_nothing_worth_sending_returns_none(self):
        plain_avoids = [
            _report("A", "AAA", 10.0, "AVOID"),
            _report("B", "BBB", 0.0, "AVOID"),
        ]
        self.assertIsNone(
            compose_brief(plain_avoids, source_label="Newest Solana pools", when=WHEN)
        )
        self.assertIsNone(compose_brief([], source_label="Newest Solana pools", when=WHEN))

    def test_hard_flag_alone_is_worth_sending(self):
        reports = [
            _report("Trap", "TRAP", 65.0, "AVOID",
                    hard_flags=["Single wallet holds 70.6% of supply (>= 50%)"])
        ]
        brief = compose_brief(reports, source_label="Established Solana pools", when=WHEN)
        self.assertIsNotNone(brief)
        self.assertIn("Hard-flag catches (1)", brief)
        self.assertIn("70.6%", brief)
        self.assertIn("Scanned 1 · 0 PROMISING · 0 WATCH · 1 AVOID", brief)

    def test_brief_stays_within_telegram_limit(self):
        reports = [
            _report(f"Token{i:02d}", f"T{i:02d}", 90.0, "PROMISING",
                    observed="x" * 200)
            for i in range(50)
        ]
        brief = compose_brief(reports, source_label="Newest Solana pools", when=WHEN)
        self.assertIsNotNone(brief)
        self.assertLessEqual(len(brief), 4096)
        self.assertIn("more — see the full report", brief)
        self.assertTrue(brief.rstrip().endswith("Scanned 50 · 50 PROMISING · 0 WATCH · 0 AVOID"))

    def test_fixture_scan_brief_end_to_end(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config = _config(Path(tmp))
            adapter = build_adapter("fixture", config, FIXTURES)
            reports = run_scan(adapter, config)
            brief = compose_brief(
                reports, source_label="Newest Solana pools", when=adapter.now_iso()
            )
        self.assertIsNotNone(brief)
        self.assertIn("SolPup (SOLPUP) — 100.0", brief)
        self.assertIn("MoonCat (MOONCAT) — 55.7", brief)
        self.assertIn("RugLet (RUGLET) — 8.3 AVOID", brief)
        self.assertIn("Single wallet holds 57.0% of supply", brief)
        self.assertIn("Scanned 3 · 1 PROMISING · 1 WATCH · 1 AVOID", brief)


class BuildNotifierTests(unittest.TestCase):
    def test_both_variables_required(self):
        cases = [
            ({}, None),
            ({"SCOUT_TELEGRAM_BOT_TOKEN": TOKEN}, None),
            ({"SCOUT_TELEGRAM_CHAT_ID": CHAT_ID}, None),
            ({"SCOUT_TELEGRAM_BOT_TOKEN": "  ", "SCOUT_TELEGRAM_CHAT_ID": CHAT_ID}, None),
            ({"SCOUT_TELEGRAM_BOT_TOKEN": TOKEN, "SCOUT_TELEGRAM_CHAT_ID": ""}, None),
            (
                {"SCOUT_TELEGRAM_BOT_TOKEN": TOKEN, "SCOUT_TELEGRAM_CHAT_ID": CHAT_ID},
                TelegramNotifier,
            ),
        ]
        for env, expected in cases:
            with self.subTest(env=sorted(env)):
                with mock.patch.dict(os.environ, env, clear=True):
                    notifier = build_notifier(transport=lambda m, p: {"ok": True})
                if expected is None:
                    self.assertIsNone(notifier)
                else:
                    self.assertIsInstance(notifier, expected)
                    self.assertEqual(notifier.chat_id, CHAT_ID)


class _RecordingTransport:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    def __call__(self, method, payload):
        self.calls.append((method, payload))
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class SendBriefTests(unittest.TestCase):
    def _notifier(self, transport):
        return TelegramNotifier(TOKEN, CHAT_ID, transport=transport)

    def test_send_success_payload_shape(self):
        transport = _RecordingTransport([{"ok": True, "result": {"message_id": 1}}])
        self.assertTrue(self._notifier(transport).send_brief("hello brief"))
        self.assertEqual(len(transport.calls), 1)
        method, payload = transport.calls[0]
        self.assertEqual(method, "sendMessage")
        self.assertEqual(payload["chat_id"], CHAT_ID)
        self.assertEqual(payload["text"], "hello brief")
        self.assertNotIn("parse_mode", payload)  # plain text: no escaping pitfalls

    def test_client_error_is_not_retried(self):
        transport = _RecordingTransport(
            [NotifyError("Telegram HTTP 401: Unauthorized", status=401)]
        )
        self.assertFalse(self._notifier(transport).send_brief("x"))
        self.assertEqual(len(transport.calls), 1)

    def test_network_error_retries_once_then_succeeds(self):
        transport = _RecordingTransport(
            [NotifyError("Telegram network error: connection refused"), {"ok": True}]
        )
        self.assertTrue(self._notifier(transport).send_brief("x"))
        self.assertEqual(len(transport.calls), 2)

    def test_network_error_retry_is_bounded(self):
        transport = _RecordingTransport(
            [NotifyError("Telegram network error: boom"),
             NotifyError("Telegram network error: boom again"),
             {"ok": True}]
        )
        self.assertFalse(self._notifier(transport).send_brief("x"))
        self.assertEqual(len(transport.calls), 2)  # initial + exactly one retry

    def test_server_error_is_retried(self):
        transport = _RecordingTransport(
            [NotifyError("Telegram HTTP 502", status=502), {"ok": True}]
        )
        self.assertTrue(self._notifier(transport).send_brief("x"))
        self.assertEqual(len(transport.calls), 2)

    def test_ok_false_response_is_a_failure_without_retry(self):
        transport = _RecordingTransport(
            [{"ok": False, "error_code": 400, "description": "chat not found"}]
        )
        self.assertFalse(self._notifier(transport).send_brief("x"))
        self.assertEqual(len(transport.calls), 1)

    def test_unexpected_transport_exception_is_isolated(self):
        transport = _RecordingTransport([RuntimeError("totally unexpected")])
        self.assertFalse(self._notifier(transport).send_brief("x"))
        self.assertEqual(len(transport.calls), 1)

    def test_token_never_reaches_the_logs(self):
        # The raw exception text deliberately contains the full Bot API
        # URL (token included), the way a careless transport might build
        # it. The notifier's redactor must strip the token before the
        # reason is logged.
        leaky = RuntimeError(
            f"POST https://api.telegram.org/bot{TOKEN}/sendMessage failed"
        )
        transport = _RecordingTransport([leaky])
        stream = io.StringIO()
        with mock.patch.object(notify, "LOGGER", Logger(stream)):
            self.assertFalse(self._notifier(transport).send_brief("x"))
        logged = stream.getvalue()
        self.assertNotIn(TOKEN, logged)
        self.assertIn("***", logged)

        # And the success path logs no token either.
        transport = _RecordingTransport([{"ok": True}])
        stream = io.StringIO()
        with mock.patch.object(notify, "LOGGER", Logger(stream)):
            self.assertTrue(self._notifier(transport).send_brief("x"))
        self.assertNotIn(TOKEN, stream.getvalue())
        self.assertIn("telegram_brief_sent", stream.getvalue())


class NotifyScanWiringTests(unittest.TestCase):
    class _Adapter:
        mode_label = "fixture"

        @staticmethod
        def now_iso():
            return WHEN

    class _RecordingNotifier:
        def __init__(self):
            self.sent = []

        def send_brief(self, text):
            self.sent.append(text)
            return True

    class _ExplodingNotifier:
        def send_brief(self, text):
            raise RuntimeError("delivery exploded")

    def test_notify_scan_sends_the_composed_brief(self):
        notifier = self._RecordingNotifier()
        reports = [_report("SolPup", "SOLPUP", 100.0, "PROMISING")]
        _notify_scan(notifier, reports, "new", self._Adapter())
        self.assertEqual(len(notifier.sent), 1)
        self.assertIn("SolPup (SOLPUP) — 100.0", notifier.sent[0])

    def test_notify_scan_skips_quiet_scans(self):
        notifier = self._RecordingNotifier()
        reports = [_report("Dead", "DEAD", 1.0, "AVOID")]
        _notify_scan(notifier, reports, "new", self._Adapter())
        self.assertEqual(notifier.sent, [])

    def test_notify_scan_swallows_notifier_errors(self):
        reports = [_report("SolPup", "SOLPUP", 100.0, "PROMISING")]
        # Must not raise: the watch loop depends on this isolation.
        _notify_scan(self._ExplodingNotifier(), reports, "new", self._Adapter())


if __name__ == "__main__":
    unittest.main()
