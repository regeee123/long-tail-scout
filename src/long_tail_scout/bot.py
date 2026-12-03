"""Telegram bot surface: the Scout with zero install.

`python3 scout.py bot --mode live` runs a long-polling Telegram bot.
Anyone who can open Telegram can use it — no clone, no terminal, no
Python: send the bot a Solana token mint (or pool) address and it
replies with the same due-diligence verdict the CLI `check` command
produces, because both run the shared core (`agent.check_candidate`).
`/scan` runs a newest-pools scan and replies with the same brief the
watch mode posts (`notify.compose_brief`). This module is a third
surface over the existing engine, beside the CLI and the MCP server —
it adds no scoring behaviour of its own.

Configuration is environment-only, mirroring notify.py:
`SCOUT_TELEGRAM_BOT_TOKEN` (required — the bot cannot exist without
one) and `SCOUT_TELEGRAM_ALLOWED_CHATS` (optional comma-separated chat
ids; empty = the bot answers anyone who finds it — see the allowlist
note in `parse_allowed_chats`).

Token hygiene follows notify.py exactly: the token is part of the Bot
API URL, so that URL is never logged, never put in an exception message
this module raises, and every failure reason passes through a redactor
before it can reach a log line.

Robustness contract:
- The HTTP transport is injectable, so tests run fully offline; no
  test in this project ever touches api.telegram.org.
- One request at a time: the polling loop is sequential, so a check in
  progress delays later messages instead of overlapping them, and a
  per-chat cooldown (default 10 s) stops one chat from monopolising
  the CoinGecko quota the operator's key carries.
- A malformed update is logged and skipped — it can never crash the
  polling loop; a failed poll backs off exponentially and retries.
- SIGINT/SIGTERM stop the loop cleanly between polls (the handler only
  sets a flag — the same audited pattern as the watch loop, R3-07).
"""

from __future__ import annotations

import html
import json
import os
import re
import signal
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import Callable, Mapping

from .agent import SOURCE_LABELS, SOURCE_NEW, _Stopper, check_candidate, run_scan
from .config import Config
from .errors import ScoutError
from .logging_util import LOGGER
from .models import RuleResult, ScoreResult, TokenCandidate
from .notify import API_BASE, TELEGRAM_MAX_CHARS, Transport, compose_brief
from .report import VERDICT_EMOJI
from .scoring import VERDICT_PROMISING

# ---------------------------------------------------------------------------
# User-facing texts (plain language; the bot is the no-install surface)
# ---------------------------------------------------------------------------

WELCOME_TEXT = """🔍 <b>Long Tail Scout</b> — audit token Solana, langsung di chat.

Kirimkan alamat mint (atau pool) token Solana apa pun, dan saya akan mengauditnya saat itu juga: skor 0–100 dari tujuh aturan yang diterbitkan terbuka, hard flag apa pun, plus cek on-chain langsung ke mint-nya (siapa yang masih bisa mencetak token baru, siapa yang bisa membekukan wallet).

Coba langsung — tempel alamat ini (mint OFFICIAL TRUMP):
6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN

<b>Perintah:</b>
• /scan — audit pool Solana terbaru sekarang juga
• /help — pesan ini

Semua angka berasal dari CoinGecko API atau rantai Solana itu sendiri — tanpa tebakan, tanpa kotak hitam. Riset otomatis, bukan saran keuangan."""

REDIRECT_TEXT = (
    "Kirimkan alamat mint atau pool token Solana, nanti saya audit — "
    "atau /scan untuk pool terbaru, /help untuk cara pakainya."
)

# Base58 alphabet (no 0, O, I, l); Solana addresses are 32–44 chars.
_ADDRESS_RE = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")

_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_BACKOFF_SECONDS = 30.0


class BotError(ScoutError):
    """A Telegram Bot API call failed. The message NEVER contains the token."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status  # HTTP status / Telegram error_code, when known


# ---------------------------------------------------------------------------
# Pure helpers (parsing + reply composition — every number traced)
# ---------------------------------------------------------------------------

def extract_address(text: str) -> str | None:
    """The first base58-looking Solana address in a message, or None."""
    match = _ADDRESS_RE.search(text or "")
    return match.group(0) if match else None


def _fmt_points(value: float) -> str:
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


# Short plain labels for the seven rules — chat surface only. The full
# reports keep the engine's rule titles; a chat reply has no room for
# "Volume / liquidity turnover" repeated four times. Keyed by the
# engine's rule title, falling back to the title itself for any rule
# this map does not know.
RULE_SHORT_LABELS = {
    "Holder concentration": "Holder",
    "Liquidity depth": "Likuiditas",
    "Liquidity vs valuation": "Likuiditas vs valuasi",
    "Volume / liquidity turnover": "Aktivitas volume",
    "Pool age": "Umur pool",
    "Buy/sell balance (24h)": "Beli vs jual",
    "Price stability (24h OHLCV)": "Stabilitas harga",
}

# A PROMISING verdict with a rule under this fraction of its maximum
# gets an explicit caution line: the total cleared the bar, but part
# of the picture scored (nearly) nothing and must not be glossed over.
_CAUTION_FRACTION = 0.20


def _short_label(rule: RuleResult) -> str:
    return RULE_SHORT_LABELS.get(rule.title, rule.title)


def _fraction(rule: RuleResult) -> float:
    return rule.points / rule.max_points


def _esc(text: str) -> str:
    """Escape a dynamic string for Telegram's HTML parse mode.

    Token names, symbols, observations and flag texts are data from
    the API/chain — a token can literally be named "<b>EVIL</b>" — so
    every dynamic string is escaped (&, <, >) before it sits next to
    the reply's own <b> labels. quote=False: only the three markup
    characters need neutralising in message text.
    """
    return html.escape(str(text), quote=False)


def _nuance_sections(score: ScoreResult) -> list[str]:
    """Bottom-line sections for a flag-free verdict (v3 layout).

    Composed only from this token's own rule results. The 📌 Intinya
    line orients with short labels + points only — no observation
    text — and the weakest rule's full observation appears exactly
    once in the whole reply, in the ⚠️ Lemah bullet, so nothing
    repeats (the v2 reply quoted the weakest observation's opening in
    the summary AND in both bullets: the same words up to three
    times). The strongest bullet is label + points only; a
    warning-shaped weakest rule is labelled weakest, never dressed up
    as the headline signal of a green verdict.
    """
    scored = [r for r in score.rules if r.max_points > 0]
    if not scored:
        return []
    strongest = max(scored, key=_fraction)
    weakest = min(scored, key=_fraction)
    strong_frac = _fraction(strongest)
    weak_frac = _fraction(weakest)
    sections: list[str] = []
    if strong_frac == weak_frac:
        # One rule at every rank: there is no strong or weak side to name.
        if strong_frac >= 1.0:
            bottom = "Semua aturan meraih poin penuh — tidak ada sisi lemah yang menonjol."
        elif strong_frac <= 0.0:
            bottom = "Semua aturan bernilai nol — tidak ada sisi kuat yang bisa dipegang."
        else:
            bottom = (
                f"Semua aturan setara di {strong_frac * 100:.0f}% dari poin "
                "maksimumnya — tidak ada yang menonjol kuat atau lemah."
            )
        sections.append(f"<b>📌 Intinya:</b> {bottom}")
    else:
        sections.append(
            "<b>📌 Intinya:</b> "
            f"Terkuat di {_esc(_short_label(strongest))} "
            f"{_fmt_points(strongest.points)}/{strongest.max_points:.0f}, "
            f"terlemah di {_esc(_short_label(weakest))} "
            f"{_fmt_points(weakest.points)}/{weakest.max_points:.0f}."
        )
        sections.append(
            f"💪 Kuat: {_esc(_short_label(strongest))} "
            f"{_fmt_points(strongest.points)}/{strongest.max_points:.0f}\n"
            f"⚠️ Lemah: {_esc(_short_label(weakest))} "
            f"{_fmt_points(weakest.points)}/{weakest.max_points:.0f} — "
            f"{_esc(weakest.observed)}"
        )
    if score.verdict == VERDICT_PROMISING:
        weak = sorted(
            (r for r in scored if _fraction(r) < _CAUTION_FRACTION),
            key=_fraction,
        )
        if weak:
            detail = ", ".join(
                f"{_short_label(r)} {_fmt_points(r.points)}/{r.max_points:.0f}" for r in weak
            )
            sections.append(
                "⚠️ Catatan: verdict tetap PROMISING dari total skor, tapi ada "
                f"aturan yang jeblok — {_esc(detail)}. Baca sebelum percaya."
            )
    return sections


def compose_check_reply(candidate: TokenCandidate, score: ScoreResult) -> str:
    """The verdict message for one checked token (v3 layout).

    Telegram-native formatting: sections separated by blank lines,
    sent with HTML parse mode — the header line and the section labels
    are bold — and the per-rule points as a vertical list under
    "Rincian poin:", one rule per line, instead of a single wrapped
    "·"-joined line. Every figure is read from the check result
    itself (the same candidate/score pair the CLI and MCP surfaces
    render): the total, the verbatim hard flags, the
    strongest/weakest rules, the on-chain badge, and the points list.
    Hard flags replace the nuance sections entirely — when a flag
    fired, the flag IS the bottom line. Every dynamic string is
    HTML-escaped (see _esc); framing text is Indonesian (the bot's
    audience); the engine's rule observations are quoted as written.
    """
    header = (
        f"<b>{VERDICT_EMOJI[score.verdict]} {_esc(candidate.name)} "
        f"({_esc(candidate.symbol)}) — {score.verdict}</b>\n"
        f"Score: {score.total:.1f} / 100"
    )
    sections = [header]
    if score.hard_flags:
        flags = ["⛔ Hard flags:"]
        flags += [f"• {_esc(flag)}" for flag in score.hard_flags]
        sections.append("\n".join(flags))
    else:
        sections += _nuance_sections(score)
    oc = candidate.onchain
    if oc is not None:
        if oc.available:
            sections.append(f"⛓ On-chain (Solana RPC): {_esc(oc.index_badge())}")
        else:
            sections.append(
                f"⛓ On-chain (Solana RPC): tidak tersedia — {_esc(oc.error)}"
            )
    rincian = ["<b>Rincian poin:</b>"]
    rincian += [
        f"{_esc(_short_label(rule))} {_fmt_points(rule.points)}/{rule.max_points:.0f}"
        for rule in score.rules
    ]
    sections.append("\n".join(rincian))
    sections.append(
        "Data provided by CoinGecko API. Automated research, not financial advice."
    )
    return "\n\n".join(sections)


def compose_scan_reply(
    reports: list, *, source_label: str, when: str
) -> str:
    """The /scan reply: the watch brief, or the all-AVOID line.

    Reuses notify.compose_brief unchanged, so a /scan answer and a
    watch-mode brief for the same scan are the same text, sent as
    plain text (no parse mode): the brief is a shared log/digest
    format whose token names are unescaped data, so HTML escaping
    stays a check-reply concern only. The brief already separates its
    sections with blank lines. When the brief is empty (nothing worth
    sending), the reply says so with the scan size and its top score —
    both read from the results.
    """
    brief = compose_brief(reports, source_label=source_label, when=when)
    if brief is not None:
        return brief
    if not reports:
        return (
            "Scan-nya kosong — belum ada pool untuk diaudit sekarang. "
            "Coba /scan lagi nanti."
        )
    top = max(report.score.total for report in reports)
    return (
        f"Tidak ada yang layak dilaporkan — semua {len(reports)} token "
        f"kembali AVOID, skor tertinggi {top:.1f}."
    )


def parse_allowed_chats(raw: str | None) -> set[int] | None:
    """Parse SCOUT_TELEGRAM_ALLOWED_CHATS into a chat-id set, or None.

    None (unset/empty) means the bot is OPEN: anyone who finds it can
    ask for checks, and every check spends the operator's CoinGecko
    quota (rate-limited client-side, but real). That is a deliberate
    choice for a public demo bot — an operator who wants a private bot
    sets the allowlist. A non-numeric entry is an operator typo and
    raises ScoutError instead of silently changing who is allowed in.
    """
    if raw is None or not raw.strip():
        return None
    allowed: set[int] = set()
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        try:
            allowed.add(int(entry))
        except ValueError:
            raise ScoutError(
                f"SCOUT_TELEGRAM_ALLOWED_CHATS entry {entry!r} is not a numeric chat id"
            ) from None
    return allowed or None


# ---------------------------------------------------------------------------
# Bot API client (injectable transport; token never logged)
# ---------------------------------------------------------------------------

class _BotApi:
    """Minimal Bot API client. `call` raises BotError; messages are redacted."""

    def __init__(
        self,
        bot_token: str,
        *,
        transport: Transport | None = None,
        poll_timeout_seconds: int = 25,
    ) -> None:
        self._bot_token = bot_token
        self._transport = transport or self._http_transport
        self._poll_timeout = poll_timeout_seconds

    def redact(self, text: str) -> str:
        """Strip the bot token from any string before it can be logged."""
        return text.replace(self._bot_token, "***") if self._bot_token else text

    def _http_transport(self, method: str, payload: dict) -> dict:
        # The token lives in this URL: it is built here and NEVER logged
        # or copied into an exception message.
        url = f"{API_BASE}/bot{self._bot_token}/{method}"
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # Long polling holds the getUpdates request open server-side;
        # the client timeout must outlast the poll window.
        timeout = self._poll_timeout + 15 if method == "getUpdates" else 15.0
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                parsed = json.loads(exc.read().decode("utf-8", errors="replace"))
                if isinstance(parsed, dict):
                    detail = str(parsed.get("description") or "")
            except Exception:
                detail = ""
            message = f"Telegram HTTP {exc.code}" + (f": {detail}" if detail else "")
            raise BotError(message, status=exc.code) from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            reason = exc.reason if isinstance(exc, urllib.error.URLError) else str(exc)
            raise BotError(f"Telegram network error: {reason}") from exc

    def call(self, method: str, payload: dict) -> dict:
        """One Bot API call; returns the parsed body on ok=true, else BotError."""
        try:
            result = self._transport(method, payload)
        except BotError:
            raise
        except Exception as exc:  # injected transport / unexpected: normalise
            raise BotError(
                self.redact(f"Telegram transport error: {type(exc).__name__}: {exc}")
            ) from exc
        if not isinstance(result, dict):
            raise BotError("Telegram API returned a non-object response")
        if not result.get("ok"):
            description = result.get("description")
            status = result.get("error_code")
            raise BotError(
                f"Telegram API refused {method}: "
                + (str(description) if description else "ok=false, no description"),
                status=status if isinstance(status, int) else None,
            )
        return result


# ---------------------------------------------------------------------------
# The bot
# ---------------------------------------------------------------------------

class TelegramBot:
    """Long-polling chat front-end over the shared Scout core."""

    def __init__(
        self,
        adapter,
        config: Config,
        *,
        bot_token: str,
        transport: Transport | None = None,
        allowed_chats: set[int] | None = None,
        cooldown_seconds: float = 10.0,
        poll_timeout_seconds: int = 25,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self._adapter = adapter
        self._config = config
        self._api = _BotApi(
            bot_token, transport=transport, poll_timeout_seconds=poll_timeout_seconds
        )
        self._allowed = allowed_chats
        self._cooldown = cooldown_seconds
        self._poll_timeout = poll_timeout_seconds
        self._clock = clock
        self._sleeper = sleeper
        self._stopper = _Stopper()
        self._offset: int | None = None
        self._last_request_at: dict[int, float] = {}

    # -- lifecycle -----------------------------------------------------------
    def stop(self) -> None:
        """Ask the polling loop to stop (the signal handlers call this too)."""
        self._stopper.request()

    def run(self) -> int:
        """Poll until SIGINT/SIGTERM. Poll failures back off; never raises."""
        previous: dict[int, object] = {}
        try:
            for sig in (signal.SIGINT, signal.SIGTERM):
                previous[sig] = signal.signal(sig, self._stopper.request)
        except (ValueError, OSError):  # not the main thread: run without handlers
            previous = {}
        LOGGER.info(
            "bot_started",
            mode=self._adapter.mode_label,
            allowlist=self._allowed is not None,
            cooldown_s=self._cooldown,
        )
        backoff = _INITIAL_BACKOFF_SECONDS
        try:
            while not self._stopper.stop:
                try:
                    self.poll_once()
                    backoff = _INITIAL_BACKOFF_SECONDS
                except Exception as exc:  # a dead network must not kill the bot
                    LOGGER.warn(
                        "bot_poll_failed",
                        reason=self._api.redact(f"{type(exc).__name__}: {exc}"),
                        backoff_s=backoff,
                    )
                    self._sleep(backoff)
                    backoff = min(backoff * 2, _MAX_BACKOFF_SECONDS)
        finally:
            for sig, handler in previous.items():
                try:
                    signal.signal(sig, handler)  # type: ignore[arg-type]
                except (ValueError, OSError):
                    pass
        if self._stopper.stop:
            LOGGER.info("shutdown_requested")
        LOGGER.info("bot_stopped")
        return 0

    def _sleep(self, seconds: float) -> None:
        remaining = seconds
        while remaining > 0 and not self._stopper.stop:
            step = min(1.0, remaining)
            self._sleeper(step)
            remaining -= step

    # -- polling ---------------------------------------------------------------
    def poll_once(self) -> int:
        """One getUpdates round. Returns how many updates were seen.

        Raises BotError when the poll itself fails (the run loop backs
        off). Individual bad updates are isolated inside the round: the
        offset advances past them first, so a poison update is never
        redelivered, and its handler failure is only logged.
        """
        payload: dict = {
            "timeout": self._poll_timeout,
            "allowed_updates": ["message"],
        }
        if self._offset is not None:
            payload["offset"] = self._offset
        result = self._api.call("getUpdates", payload)
        updates = result.get("result")
        if not isinstance(updates, list):
            raise BotError("Telegram getUpdates returned no result list")
        for update in updates:
            if isinstance(update, dict) and isinstance(update.get("update_id"), int):
                self._offset = update["update_id"] + 1
            try:
                self.handle_update(update)
            except Exception as exc:  # one bad update never crashes polling
                LOGGER.error(
                    "bot_update_failed",
                    error=self._api.redact(f"{type(exc).__name__}: {exc}"),
                )
        return len(updates)

    # -- update handling ---------------------------------------------------------
    def handle_update(self, update: object) -> None:
        """Route one update. Malformed shapes are ignored, never raised on."""
        if not isinstance(update, dict):
            return
        message = update.get("message")
        if not isinstance(message, dict):
            return
        chat = message.get("chat")
        if not isinstance(chat, dict):
            return
        try:
            chat_id = int(chat.get("id"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return
        text = message.get("text")
        if not isinstance(text, str) or not text.strip():
            return  # photos, stickers, joins: nothing to audit, stay silent
        if self._allowed is not None and chat_id not in self._allowed:
            LOGGER.info("bot_message_rejected", chat_id=chat_id, reason="not in allowlist")
            return
        stripped = text.strip()
        if stripped.startswith("/"):
            command = stripped.split()[0].split("@")[0].lower()
            if command in ("/start", "/help"):
                self.send_message(chat_id, WELCOME_TEXT, html=True)
            elif command == "/scan":
                self._do_scan(chat_id)
            else:
                self.send_message(chat_id, REDIRECT_TEXT)
            return
        address = extract_address(stripped)
        if address is None:
            self.send_message(chat_id, REDIRECT_TEXT)
            return
        self._do_check(chat_id, address)

    def send_message(self, chat_id: int, text: str, *, html: bool = False) -> bool:
        """Best-effort reply. Returns False (logged, redacted) on failure.

        html=True sends with Telegram's HTML parse mode and is used
        ONLY for texts this module composed and escaped itself (the
        welcome and the check reply). Everything else — the /scan
        brief, errors, redirects, cooldown notes — goes as plain text,
        exactly like notify's sends, so unescaped dynamic text can
        never be parsed as markup.
        """
        if len(text) > TELEGRAM_MAX_CHARS:
            cut = text.rfind("\n", 0, TELEGRAM_MAX_CHARS - 1)
            text = text[: cut if cut > 0 else TELEGRAM_MAX_CHARS - 1] + "…"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        if html:
            payload["parse_mode"] = "HTML"
        try:
            self._api.call("sendMessage", payload)
            return True
        except Exception as exc:
            LOGGER.warn(
                "bot_reply_failed",
                chat_id=chat_id,
                reason=self._api.redact(f"{type(exc).__name__}: {exc}"),
            )
            return False

    # -- commands ---------------------------------------------------------------
    def _cooldown_gate(self, chat_id: int) -> float | None:
        """None if this chat may run a request now, else seconds to wait.

        The timestamp is recorded when a request is ACCEPTED, so the
        cooldown window starts at request time, not completion time.
        """
        now = self._clock()
        last = self._last_request_at.get(chat_id)
        if last is not None and now - last < self._cooldown:
            return self._cooldown - (now - last)
        self._last_request_at[chat_id] = now
        return None

    def _do_check(self, chat_id: int, address: str) -> None:
        wait = self._cooldown_gate(chat_id)
        if wait is not None:
            self.send_message(
                chat_id,
                f"⏳ Satu-satu dulu — satu pemeriksaan tiap "
                f"{self._cooldown:.0f} detik per chat. Coba lagi dalam {wait:.0f} detik.",
            )
            return
        try:
            candidate, score = check_candidate(self._adapter, address)
        except ScoutError as exc:
            self.send_message(
                chat_id, f"⚠️ Alamat itu tidak bisa saya audit: {self._api.redact(str(exc))}"
            )
            return
        except Exception as exc:  # the core promises isolation, but never trust it
            LOGGER.error(
                "bot_check_failed",
                error=self._api.redact(f"{type(exc).__name__}: {exc}"),
            )
            self.send_message(
                chat_id, "⚠️ Ada yang salah saat mengaudit alamat itu — coba lagi ya."
            )
            return
        self.send_message(chat_id, compose_check_reply(candidate, score), html=True)

    def _do_scan(self, chat_id: int) -> None:
        wait = self._cooldown_gate(chat_id)
        if wait is not None:
            self.send_message(
                chat_id,
                f"⏳ Satu-satu dulu — satu pemeriksaan tiap "
                f"{self._cooldown:.0f} detik per chat. Coba lagi dalam {wait:.0f} detik.",
            )
            return
        # Like the MCP server, a bot scan writes its report files to a
        # fresh temp dir so chat traffic never clobbers a report folder
        # the operator is reading.
        report_dir = Path(tempfile.mkdtemp(prefix="scout-bot-scan-"))
        config = replace(self._config, report_dir=report_dir)
        try:
            reports = run_scan(self._adapter, config, source=SOURCE_NEW)
        except Exception as exc:
            LOGGER.error(
                "bot_scan_failed",
                error=self._api.redact(f"{type(exc).__name__}: {exc}"),
            )
            self.send_message(
                chat_id, "⚠️ Scan kali ini gagal — coba lagi sebentar lagi."
            )
            return
        self.send_message(
            chat_id,
            compose_scan_reply(
                reports,
                source_label=SOURCE_LABELS[SOURCE_NEW],
                when=self._adapter.now_iso(),
            ),
        )


# ---------------------------------------------------------------------------
# Construction (environment-only config, like the rest of the project)
# ---------------------------------------------------------------------------

def build_bot(
    adapter,
    config: Config,
    *,
    transport: Transport | None = None,
    environ: Mapping[str, str] | None = None,
) -> TelegramBot:
    """Build the bot from the environment, or raise ScoutError.

    The bot token is the one hard requirement: without
    SCOUT_TELEGRAM_BOT_TOKEN there is no bot, and that is a clean
    configuration error (the CLI turns it into exit 2), not a crash.
    Live mode's CoinGecko key requirement is enforced earlier, when
    the adapter is built.
    """
    env = os.environ if environ is None else environ
    token = (env.get("SCOUT_TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        raise ScoutError(
            "bot mode needs SCOUT_TELEGRAM_BOT_TOKEN — create a bot with "
            "@BotFather, put its token in the environment (or .env), and retry"
        )
    allowed = parse_allowed_chats(env.get("SCOUT_TELEGRAM_ALLOWED_CHATS"))
    return TelegramBot(
        adapter, config, bot_token=token, transport=transport, allowed_chats=allowed
    )


def run_bot(bot: TelegramBot) -> int:
    return bot.run()
