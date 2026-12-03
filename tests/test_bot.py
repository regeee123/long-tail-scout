"""Telegram bot tests — scripted transport, never the network.

No test in this file can reach api.telegram.org: every bot is built
with an injected fake transport, and the one subprocess test only
proves the missing-token configuration error (which is raised before
any polling could start).
"""

import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from long_tail_scout import bot as bot_module  # noqa: E402
from long_tail_scout.agent import build_adapter, check_candidate  # noqa: E402
from long_tail_scout.bot import (  # noqa: E402
    REDIRECT_TEXT,
    WELCOME_TEXT,
    BotError,
    TelegramBot,
    build_bot,
    compose_check_reply,
    compose_scan_reply,
    extract_address,
    parse_allowed_chats,
)
from long_tail_scout.config import Config  # noqa: E402
from long_tail_scout.errors import ScoutError  # noqa: E402
from long_tail_scout.logging_util import Logger  # noqa: E402
from long_tail_scout.models import (  # noqa: E402
    OnChainVerification,
    RuleResult,
    ScoreResult,
    TokenCandidate,
)

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"
TOKEN = "123456:FAKE-token-for-tests-only"
SOLPUP_MINT = "SoLPupToken1111111111111111111111111111111"
TRUMP_MINT = "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN"
CHAT = 4242
OTHER_CHAT = 777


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


def _update(update_id, chat_id, text):
    return {
        "update_id": update_id,
        "message": {"message_id": update_id, "chat": {"id": chat_id}, "text": text},
    }


class _FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class _FakeTelegram:
    """Scripted Bot API transport: (method, payload) -> dict. No network.

    `script` is a list of getUpdates results (each a list of updates);
    once exhausted, getUpdates returns an empty list. sendMessage calls
    are recorded in `sent`.
    """

    def __init__(self, script=(), *, on_poll=None):
        self.calls = []
        self.sent = []
        self._script = list(script)
        self._on_poll = on_poll

    def __call__(self, method, payload):
        self.calls.append((method, payload))
        if method == "sendMessage":
            self.sent.append(payload)
            return {"ok": True, "result": {"message_id": len(self.sent)}}
        if method == "getUpdates":
            if self._on_poll is not None:
                self._on_poll()
            updates = self._script.pop(0) if self._script else []
            return {"ok": True, "result": updates}
        raise AssertionError(f"unexpected method {method}")


class _BotTestCase(unittest.TestCase):
    def _bot(self, transport, *, allowed=None, cooldown=10.0, clock=None):
        import tempfile

        config = _config(Path(tempfile.mkdtemp()))
        adapter = build_adapter("fixture", config, FIXTURES)
        return TelegramBot(
            adapter,
            config,
            bot_token=TOKEN,
            transport=transport,
            allowed_chats=allowed,
            cooldown_seconds=cooldown,
            clock=clock or _FakeClock(),
            sleeper=lambda _s: None,
        )

    def _sent_texts(self, transport):
        return [payload["text"] for payload in transport.sent]


class ExtractAddressTests(unittest.TestCase):
    def test_plain_address(self):
        self.assertEqual(extract_address(SOLPUP_MINT), SOLPUP_MINT)
        self.assertEqual(extract_address(TRUMP_MINT), TRUMP_MINT)

    def test_address_inside_a_sentence(self):
        text = f"hey, is this one safe? {SOLPUP_MINT} — saw it in a chat"
        self.assertEqual(extract_address(text), SOLPUP_MINT)

    def test_no_address(self):
        self.assertIsNone(extract_address("hello scout, what is a hard flag?"))
        self.assertIsNone(extract_address("too short: Abc123"))
        # Base58 excludes 0, O, I and l — this string can never be an address.
        self.assertIsNone(extract_address("0OIl0OIl0OIl0OIl0OIl0OIl0OIl0OIl0OIl"))
        self.assertIsNone(extract_address(""))


class ComposeReplyTests(_BotTestCase):
    def test_check_reply_traces_the_fixture_result(self):
        import tempfile

        config = _config(Path(tempfile.mkdtemp()))
        adapter = build_adapter("fixture", config, FIXTURES)
        candidate, score = check_candidate(adapter, SOLPUP_MINT)
        reply = compose_check_reply(candidate, score)
        self.assertIn("<b>🟢 SolPup (SOLPUP) — PROMISING</b>", reply)
        self.assertIn("Score: 100.0 / 100", reply)
        # SOLPUP scores full points on every rule, so the bottom line
        # says exactly that — no strongest/weakest theatre, no caution.
        self.assertIn(
            "<b>📌 Intinya:</b> Semua aturan meraih poin penuh — "
            "tidak ada sisi lemah yang menonjol.",
            reply,
        )
        self.assertNotIn("Catatan:", reply)
        # Sections breathe: a blank line separates header from Intinya.
        self.assertIn("Score: 100.0 / 100\n\n<b>📌 Intinya:</b>", reply)
        # The points list is vertical — one rule per line under a bold
        # heading, short plain labels, no "·"-joined mega-line.
        self.assertIn(
            "<b>Rincian poin:</b>\n"
            "Holder 25/25\n"
            "Likuiditas 20/20\n"
            "Likuiditas vs valuasi 10/10\n"
            "Aktivitas volume 15/15\n"
            "Umur pool 10/10\n"
            "Beli vs jual 10/10\n"
            "Stabilitas harga 10/10",
            reply,
        )
        self.assertNotIn("Holder 25/25 ·", reply)
        # The old incoherent lines are gone from bot replies.
        self.assertNotIn("Top signal", reply)
        self.assertNotIn("Why:", reply)
        self.assertNotIn("Full report fields:", reply)
        # Fixture mode discloses the skipped on-chain read, never fakes it.
        self.assertIn("tidak tersedia — skipped in fixture mode", reply)
        self.assertIn("Data provided by CoinGecko API", reply)

    def test_check_reply_trump_figures_from_the_committed_sample(self):
        # The exact figures of reports-established/trump-6p6xgHyF.md —
        # this locks the worked example quoted in the tutorial.
        def rule(rid, title, pts, mx, obs):
            return RuleResult(rule_id=rid, title=title, points=pts,
                              max_points=mx, observed=obs, explanation="", sources=[])

        candidate = TokenCandidate(
            token_address=TRUMP_MINT,
            pool_address="3C5YE97HADPDxZehYq9Cis8AXr9aNyrUsczKzE1nDbW9",
            name="OFFICIAL TRUMP",
            symbol="TRUMP",
            onchain=OnChainVerification(
                mint_address=TRUMP_MINT, available=True,
                endpoint="https://api.mainnet-beta.solana.com",
                fetched_at="2026-12-03T14:10:57Z", slot=476999589,
                mint_authority=None, freeze_authority=None, decimals=6,
                supply_ui=999998715.59,
            ),
        )
        score = ScoreResult(
            total=65.0, verdict="AVOID",
            hard_flags=[
                "Single wallet holds 70.6% of supply (>= 50%): "
                "one actor can end this market at will."
            ],
            rules=[
                rule("holder_concentration", "Holder concentration", 0.0, 25, "x"),
                rule("liquidity_depth", "Liquidity depth", 20.0, 20, "x"),
                rule("liquidity_vs_valuation", "Liquidity vs valuation", 0.0, 10, "x"),
                rule("turnover", "Volume / liquidity turnover", 15.0, 15, "x"),
                rule("pool_age", "Pool age", 10.0, 10, "x"),
                rule("flow_balance", "Buy/sell balance (24h)", 10.0, 10, "x"),
                rule("price_stability", "Price stability (24h OHLCV)", 10.0, 10, "x"),
            ],
        )
        reply = compose_check_reply(candidate, score)
        self.assertIn("<b>🔴 OFFICIAL TRUMP (TRUMP) — AVOID</b>", reply)
        self.assertIn("Score: 65.0 / 100", reply)
        # The flag text is verbatim in content; on the wire it is
        # HTML-escaped (">=" → "&gt;=") because the reply is sent with
        # HTML parse mode — Telegram renders it back as ">=".
        self.assertIn(
            "Single wallet holds 70.6% of supply (&gt;= 50%): "
            "one actor can end this market at will.",
            reply,
        )
        # Hard flags are the headline: the nuance sections step aside,
        # and a blank line separates the header from the flag block.
        self.assertIn("Score: 65.0 / 100\n\n⛔ Hard flags:", reply)
        self.assertNotIn("📌 Intinya:", reply)
        self.assertNotIn("💪 Kuat", reply)
        self.assertNotIn("⚠️ Lemah", reply)
        self.assertNotIn("Top signal", reply)
        self.assertIn("mint revoked · freeze revoked", reply)
        self.assertIn(
            "<b>Rincian poin:</b>\n"
            "Holder 0/25\n"
            "Likuiditas 20/20\n"
            "Likuiditas vs valuasi 0/10\n"
            "Aktivitas volume 15/15\n"
            "Umur pool 10/10\n"
            "Beli vs jual 10/10\n"
            "Stabilitas harga 10/10",
            reply,
        )

    def test_check_reply_promising_with_a_zero_rule_warns_plainly(self):
        # Regression: the owner's live STONK check (73.2 PROMISING).
        # The old format headlined the WEAKEST rule — a manufactured-
        # volume warning that scored 0/15 — as the "Top signal" under a
        # green verdict. The reply must now name it as the weakest rule
        # and carry the explicit caution line.
        def rule(rid, title, pts, mx, obs):
            return RuleResult(rule_id=rid, title=title, points=pts,
                              max_points=mx, observed=obs, explanation="", sources=[])

        candidate = TokenCandidate(
            token_address="6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx",
            pool_address="Pool", name="STONK", symbol="STONK",
            onchain=OnChainVerification(
                mint_address="6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx",
                available=True, endpoint="https://api.mainnet-beta.solana.com",
                fetched_at="2026-12-03T15:12:00Z", slot=477000000,
                mint_authority=None, freeze_authority=None, decimals=9,
                supply_ui=999_000_000.0,
            ),
        )
        turnover_observed = (
            "24h volume $10,795,886 = 18.76x the reserve; extreme churn "
            "relative to depth: consistent with manufactured volume"
        )
        score = ScoreResult(
            total=73.2, verdict="PROMISING", hard_flags=[],
            rules=[
                rule("holder_concentration", "Holder concentration", 25.0, 25,
                     "top-10 holders control 18.0% of supply; largest wallet 4.0%"),
                rule("liquidity_depth", "Liquidity depth", 20.0, 20,
                     "pool reserve $575,000"),
                rule("liquidity_vs_valuation", "Liquidity vs valuation", 0.3, 10,
                     "reserve is 0.30% of FDV"),
                rule("turnover", "Volume / liquidity turnover", 0.0, 15,
                     turnover_observed),
                rule("pool_age", "Pool age", 10.0, 10, "pool age 400.0 hours"),
                rule("buy_sell_balance", "Buy/sell balance (24h)", 10.0, 10,
                     "5,100 buys vs 4,900 sells (51% buys)"),
                rule("price_stability", "Price stability (24h OHLCV)", 7.9, 10,
                     "price is 21.0% below its 24h peak"),
            ],
        )
        reply = compose_check_reply(candidate, score)
        self.assertIn("<b>🟢 STONK (STONK) — PROMISING</b>", reply)
        self.assertIn("Score: 73.2 / 100", reply)
        # The warning is labelled weakest — with its full text — and is
        # never again dressed up as the headline signal of a green verdict.
        self.assertIn(f"⚠️ Lemah: Aktivitas volume 0/15 — {turnover_observed}", reply)
        self.assertNotIn("Top signal", reply)
        self.assertIn("💪 Kuat: Holder 25/25", reply)
        # The bottom line orients with labels + points only — no
        # observation text — strongest first.
        self.assertIn(
            "<b>📌 Intinya:</b> Terkuat di Holder 25/25, "
            "terlemah di Aktivitas volume 0/15.",
            reply,
        )
        # No repetition: the weakest rule's full observation occurs
        # exactly once in the whole reply (v2 quoted its opening three
        # times), and the strongest rule's observation not at all.
        self.assertEqual(reply.count(turnover_observed), 1)
        self.assertNotIn("largest wallet 4.0%", reply)
        # Sections breathe: blank lines between header, Intinya, the
        # 💪/⚠️ block, the caution, and the points list.
        self.assertIn("Score: 73.2 / 100\n\n<b>📌 Intinya:</b>", reply)
        self.assertIn("0/15.\n\n💪 Kuat:", reply)
        self.assertIn("manufactured volume\n\n⚠️ Catatan:", reply)
        self.assertIn("\n\n<b>Rincian poin:</b>\n", reply)
        # Both sub-20% rules are named in the caution line, worst first.
        self.assertIn(
            "⚠️ Catatan: verdict tetap PROMISING dari total skor, tapi ada "
            "aturan yang jeblok — Aktivitas volume 0/15, "
            "Likuiditas vs valuasi 0.3/10. Baca sebelum percaya.",
            reply,
        )
        self.assertIn("mint revoked · freeze revoked", reply)
        # The points list is vertical, one rule per line.
        self.assertIn(
            "<b>Rincian poin:</b>\n"
            "Holder 25/25\n"
            "Likuiditas 20/20\n"
            "Likuiditas vs valuasi 0.3/10\n"
            "Aktivitas volume 0/15\n"
            "Umur pool 10/10\n"
            "Beli vs jual 10/10\n"
            "Stabilitas harga 7.9/10",
            reply,
        )
        self.assertNotIn("Holder 25/25 ·", reply)

    def test_check_reply_escapes_a_hostile_token_name(self):
        # Token names are attacker-controlled data from the API: markup
        # inside a name must reach Telegram as inert text, never as
        # formatting — while the reply's own <b> labels stay real.
        candidate = TokenCandidate(
            token_address=SOLPUP_MINT, pool_address="Pool",
            name="<b>EVIL</b> & <script>", symbol="EV<L",
            onchain=None,
        )
        score = ScoreResult(total=10.0, verdict="AVOID", rules=[], hard_flags=[])
        reply = compose_check_reply(candidate, score)
        self.assertIn("&lt;b&gt;EVIL&lt;/b&gt; &amp; &lt;script&gt;", reply)
        self.assertIn("EV&lt;L", reply)
        self.assertNotIn("<b>EVIL</b>", reply)
        self.assertNotIn("<script>", reply)
        self.assertTrue(reply.startswith("<b>🔴 "))
        # The send declares HTML parse mode, so Telegram renders the
        # reply's own markup and shows the escaped name as plain text.
        transport = _FakeTelegram()
        bot = self._bot(transport)
        self.assertTrue(bot.send_message(CHAT, reply, html=True))
        payload = transport.sent[0]
        self.assertEqual(payload["parse_mode"], "HTML")
        self.assertIn("&lt;script&gt;", payload["text"])

    def test_scan_reply_all_avoid_line(self):
        def report(total):
            candidate = TokenCandidate(
                token_address="Mint", pool_address="Pool", name="T", symbol="T"
            )
            score = ScoreResult(total=total, verdict="AVOID", rules=[], hard_flags=[])
            return type("R", (), {"candidate": candidate, "score": score})()

        reply = compose_scan_reply(
            [report(12.0), report(31.5)],
            source_label="Newest Solana pools",
            when="2026-12-03T13:42:22Z",
        )
        self.assertEqual(
            reply,
            "Tidak ada yang layak dilaporkan — semua 2 token kembali AVOID, "
            "skor tertinggi 31.5.",
        )
        self.assertNotIn("Top signal", reply)


class UpdateHandlingTests(_BotTestCase):
    def test_start_and_help_send_the_welcome(self):
        for command in ("/start", "/help"):
            with self.subTest(command=command):
                transport = _FakeTelegram()
                bot = self._bot(transport)
                bot.handle_update(_update(1, CHAT, command))
                self.assertEqual(self._sent_texts(transport), [WELCOME_TEXT])
                self.assertIn("tempel", WELCOME_TEXT.lower())
                self.assertIn(TRUMP_MINT, WELCOME_TEXT)
                self.assertEqual(transport.sent[0]["chat_id"], CHAT)

    def test_address_message_gets_the_verdict(self):
        transport = _FakeTelegram()
        bot = self._bot(transport)
        bot.handle_update(_update(1, CHAT, SOLPUP_MINT))
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 1)
        self.assertIn("SolPup (SOLPUP) — PROMISING", texts[0])
        self.assertIn("Score: 100.0 / 100", texts[0])

    def test_unknown_address_gets_a_clean_error_not_a_crash(self):
        transport = _FakeTelegram()
        bot = self._bot(transport)
        bot.handle_update(_update(1, CHAT, "UnknownToken111111111111111111111111111111"))
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 1)
        self.assertIn("tidak bisa saya audit", texts[0])
        self.assertIn("not in the fixture pool sets", texts[0])

    def test_unknown_text_and_unknown_command_redirect(self):
        for text in ("what is a rug pull?", "/moon", "/startx"):
            with self.subTest(text=text):
                transport = _FakeTelegram()
                bot = self._bot(transport)
                bot.handle_update(_update(1, CHAT, text))
                self.assertEqual(self._sent_texts(transport), [REDIRECT_TEXT])

    def test_non_text_and_malformed_updates_are_ignored(self):
        transport = _FakeTelegram()
        bot = self._bot(transport)
        for junk in (
            None,
            "not a dict",
            {},
            {"update_id": 1},
            {"message": {"chat": {"id": CHAT}}},  # no text
            {"message": {"chat": {}, "text": "/start"}},  # no chat id
            {"message": {"chat": {"id": "not-a-number"}, "text": "/start"}},
            {"edited_message": {"chat": {"id": CHAT}, "text": "/start"}},
        ):
            bot.handle_update(junk)  # must never raise
        self.assertEqual(transport.sent, [])

    def test_scan_command_replies_with_the_brief(self):
        transport = _FakeTelegram()
        bot = self._bot(transport)
        bot.handle_update(_update(1, CHAT, "/scan"))
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 1)
        self.assertIn("Long Tail Scout — watch brief", texts[0])
        self.assertIn("SolPup (SOLPUP) — 100.0", texts[0])
        self.assertIn("Scanned 3 · 1 PROMISING · 1 WATCH · 1 AVOID", texts[0])
        # The brief is a shared plain-text format (notify sends it
        # too): the bot sends it with NO parse mode, so unescaped
        # token names in it can never be parsed as markup.
        self.assertNotIn("parse_mode", transport.sent[0])


class CooldownAndAllowlistTests(_BotTestCase):
    def test_second_check_inside_the_cooldown_is_refused_politely(self):
        clock = _FakeClock()
        transport = _FakeTelegram()
        bot = self._bot(transport, clock=clock)
        bot.handle_update(_update(1, CHAT, SOLPUP_MINT))
        bot.handle_update(_update(2, CHAT, SOLPUP_MINT))
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 2)
        self.assertIn("PROMISING", texts[0])
        self.assertIn("Satu-satu dulu", texts[1])
        # After the window, the same chat is served again.
        clock.advance(11)
        bot.handle_update(_update(3, CHAT, SOLPUP_MINT))
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 3)
        self.assertIn("PROMISING", texts[2])

    def test_cooldown_is_per_chat(self):
        clock = _FakeClock()
        transport = _FakeTelegram()
        bot = self._bot(transport, clock=clock)
        bot.handle_update(_update(1, CHAT, SOLPUP_MINT))
        bot.handle_update(_update(2, OTHER_CHAT, SOLPUP_MINT))
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 2)
        self.assertTrue(all("PROMISING" in t for t in texts))

    def test_allowlist_rejects_strangers_silently(self):
        transport = _FakeTelegram()
        bot = self._bot(transport, allowed={CHAT})
        bot.handle_update(_update(1, OTHER_CHAT, "/start"))
        bot.handle_update(_update(2, OTHER_CHAT, SOLPUP_MINT))
        self.assertEqual(transport.sent, [])  # not even a refusal leaks out
        bot.handle_update(_update(3, CHAT, "/start"))
        self.assertEqual(self._sent_texts(transport), [WELCOME_TEXT])

    def test_parse_allowed_chats(self):
        self.assertIsNone(parse_allowed_chats(None))
        self.assertIsNone(parse_allowed_chats(""))
        self.assertIsNone(parse_allowed_chats("   "))
        self.assertEqual(parse_allowed_chats("123, -456 ,789"), {123, -456, 789})
        with self.assertRaises(ScoutError):
            parse_allowed_chats("123,abc")


class PollingTests(_BotTestCase):
    def test_poll_once_advances_offset_and_isolates_poison(self):
        script = [[
            {"update_id": 10},  # no message at all
            "totally malformed",
            _update(11, CHAT, "/start"),
            {"update_id": 12, "message": {"chat": {"id": CHAT}, "text": 5}},
        ]]
        transport = _FakeTelegram(script=script)
        bot = self._bot(transport)
        seen = bot.poll_once()  # must not raise on any of the above
        self.assertEqual(seen, 4)
        self.assertEqual(self._sent_texts(transport), [WELCOME_TEXT])
        # The next poll asks only for updates after the last one seen.
        bot.poll_once()
        get_updates = [p for m, p in transport.calls if m == "getUpdates"]
        self.assertEqual(get_updates[-1]["offset"], 13)
        self.assertEqual(get_updates[-1]["timeout"], 25)

    def test_poll_failure_raises_boterror_for_the_run_loop(self):
        def broken(method, payload):
            raise RuntimeError("network is down")

        bot = self._bot(broken)
        with self.assertRaises(BotError):
            bot.poll_once()

    def test_run_loop_survives_poll_failures_and_stops_cleanly(self):
        attempts = {"n": 0}
        holder = {}

        def flaky(method, payload):
            if method == "sendMessage":
                return {"ok": True, "result": {}}
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise RuntimeError("still down")
            holder["bot"].stop()
            return {"ok": True, "result": []}

        stream = io.StringIO()
        bot = self._bot(flaky)
        holder["bot"] = bot
        with mock.patch.object(bot_module, "LOGGER", Logger(stream)):
            self.assertEqual(bot.run(), 0)
        logged = stream.getvalue()
        self.assertIn("bot_started", logged)
        self.assertIn("bot_poll_failed", logged)  # failures logged, loop lived
        self.assertIn("bot_stopped", logged)
        self.assertGreaterEqual(attempts["n"], 3)

    def test_token_never_reaches_the_logs(self):
        leaky_url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"

        def leaky(method, payload):
            raise RuntimeError(f"POST {leaky_url} failed")

        holder = {}

        def leaky_then_stop(method, payload):
            if method == "sendMessage":
                return {"ok": True, "result": {}}
            holder["bot"].stop()
            raise RuntimeError(f"POST {leaky_url} failed")

        stream = io.StringIO()
        bot = self._bot(leaky)
        holder["bot"] = bot
        with mock.patch.object(bot_module, "LOGGER", Logger(stream)):
            self.assertFalse(bot.send_message(CHAT, "hello"))
        self.assertNotIn(TOKEN, stream.getvalue())
        self.assertIn("***", stream.getvalue())

        stream = io.StringIO()
        bot = self._bot(leaky_then_stop)
        holder["bot"] = bot
        with mock.patch.object(bot_module, "LOGGER", Logger(stream)):
            self.assertEqual(bot.run(), 0)
        self.assertNotIn(TOKEN, stream.getvalue())


class BuildBotTests(_BotTestCase):
    def test_missing_token_is_a_clean_config_error(self):
        import tempfile

        config = _config(Path(tempfile.mkdtemp()))
        adapter = build_adapter("fixture", config, FIXTURES)
        with self.assertRaises(ScoutError) as ctx:
            build_bot(adapter, config, transport=lambda m, p: {"ok": True}, environ={})
        self.assertIn("SCOUT_TELEGRAM_BOT_TOKEN", str(ctx.exception))

    def test_build_bot_reads_token_and_allowlist(self):
        import tempfile

        config = _config(Path(tempfile.mkdtemp()))
        adapter = build_adapter("fixture", config, FIXTURES)
        bot = build_bot(
            adapter,
            config,
            transport=lambda m, p: {"ok": True},
            environ={
                "SCOUT_TELEGRAM_BOT_TOKEN": TOKEN,
                "SCOUT_TELEGRAM_ALLOWED_CHATS": "111,-222",
            },
        )
        self.assertIsInstance(bot, TelegramBot)
        # Behavioural proof of the allowlist: 111 is served, 333 is not.
        transport = _FakeTelegram()
        bot = build_bot(
            adapter,
            config,
            transport=transport,
            environ={
                "SCOUT_TELEGRAM_BOT_TOKEN": TOKEN,
                "SCOUT_TELEGRAM_ALLOWED_CHATS": "111",
            },
        )
        bot.handle_update(_update(1, 333, "/start"))
        self.assertEqual(transport.sent, [])
        bot.handle_update(_update(2, 111, "/start"))
        self.assertEqual(len(transport.sent), 1)

    def test_cli_bot_without_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "SCOUT_TELEGRAM_BOT_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(REPO / "scout.py"), "bot", "--mode", "fixture"],
            capture_output=True, text=True, cwd=REPO, timeout=60, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("SCOUT_TELEGRAM_BOT_TOKEN", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_fixture_bot_end_to_end_over_scripted_transport(self):
        # The documented offline demo path: fixture adapter + injected
        # transport, driven through the real polling loop.
        holder = {}
        script = [[_update(1, CHAT, "/start"), _update(2, CHAT, SOLPUP_MINT)]]

        def on_poll():
            if holder.get("polled"):
                holder["bot"].stop()
            holder["polled"] = True

        transport = _FakeTelegram(script=script, on_poll=on_poll)
        bot = self._bot(transport)
        holder["bot"] = bot
        self.assertEqual(bot.run(), 0)
        texts = self._sent_texts(transport)
        self.assertEqual(len(texts), 2)
        self.assertEqual(texts[0], WELCOME_TEXT)
        self.assertIn("SolPup (SOLPUP) — PROMISING", texts[1])
        # The welcome and the check reply are composed + escaped by
        # the bot itself, so both go out with HTML parse mode (their
        # <b> labels render bold); previews stay disabled and the
        # Telegram size limit is respected.
        for payload in transport.sent:
            self.assertEqual(payload["parse_mode"], "HTML")
            self.assertTrue(payload["disable_web_page_preview"])
            self.assertLessEqual(len(payload["text"]), 4096)


if __name__ == "__main__":
    unittest.main()
