"""Telegram brief delivery for watch mode.

Delivery inside a channel people already use: when a watch cycle finds
something worth a human's attention — a PROMISING or WATCH verdict, or a
hard-flag catch (the TRUMP pattern: points said one thing, a published
hard flag said AVOID) — the agent posts one compact brief to a Telegram
chat via the Bot API. Single `scan` runs never notify; this module is
only wired into the watch loop.

Configuration is environment-only, mirroring the Solana RPC layer:
`SCOUT_TELEGRAM_BOT_TOKEN` + `SCOUT_TELEGRAM_CHAT_ID`. Delivery is OFF
unless both are set; a missing variable is a configuration choice, never
an error.

Token hygiene: the bot token is part of the Bot API URL
(`https://api.telegram.org/bot<token>/sendMessage`), so that URL is
never logged, never put in an exception message this module raises, and
every failure reason is passed through a redactor that replaces the
token before it can reach a log line or a report.

Reliability: `send_brief` NEVER raises. A failed delivery (network,
4xx, bad token) is logged with its reason and the watch loop continues;
retries are bounded at one, and only for transient failures (network
errors, 429, 5xx) — a 4xx refusal will still be refused a second later.
The HTTP transport is injectable so tests run fully offline, exactly
like the Solana RPC client.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable

from .errors import ScoutError
from .logging_util import LOGGER
from .report import TokenReport, top_signal
from .scoring import VERDICT_AVOID, VERDICT_PROMISING, VERDICT_WATCH

API_BASE = "https://api.telegram.org"

# Telegram's hard sendMessage limit is 4,096 characters; compose to a
# slightly smaller target so the truncation note always fits.
TELEGRAM_MAX_CHARS = 4096
_BRIEF_TARGET_CHARS = 4000

# (method, payload) -> the parsed JSON response body. Injectable for tests.
Transport = Callable[[str, dict], dict]


class NotifyError(ScoutError):
    """A Telegram delivery failed. The message NEVER contains the token."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status  # HTTP status / Telegram error_code, when known


# ---------------------------------------------------------------------------
# Brief composition (pure: scan reports in, text or None out)
# ---------------------------------------------------------------------------

def _token_line(report: TokenReport) -> str:
    candidate, score = report.candidate, report.score
    line = f"• {candidate.name} ({candidate.symbol}) — {score.total:.1f}"
    signal = top_signal(score)
    if signal:
        line += f" · {signal}"
    return line


def _flag_groups(report: TokenReport) -> list[str]:
    candidate, score = report.candidate, report.score
    lines = [f"• {candidate.name} ({candidate.symbol}) — {score.total:.1f} AVOID"]
    lines += [f"  ⚠ {flag}" for flag in score.hard_flags]
    return lines


def compose_brief(
    reports: list[TokenReport], *, source_label: str, when: str
) -> str | None:
    """Compose the watch brief for one completed scan, or None.

    None means "nothing worth sending": no PROMISING, no WATCH and no
    hard-flag catch in this scan. Every number in the brief is read from
    the scan's own ScoreResult objects — nothing is recomputed here.
    Sections are trimmed lowest-value-first (WATCH, then PROMISING, then
    hard-flag catches) if the brief would exceed Telegram's size limit.
    """
    promising = [r for r in reports if r.score.verdict == VERDICT_PROMISING]
    watch = [r for r in reports if r.score.verdict == VERDICT_WATCH]
    flagged = [r for r in reports if r.score.hard_flags]
    if not (promising or watch or flagged):
        return None

    counts = {VERDICT_PROMISING: len(promising), VERDICT_WATCH: len(watch),
              VERDICT_AVOID: sum(1 for r in reports if r.score.verdict == VERDICT_AVOID)}
    header = [
        "🔍 Long Tail Scout — watch brief",
        f"Source: {source_label} · {when}",
        "",
    ]
    summary = (
        f"Scanned {len(reports)} · {counts[VERDICT_PROMISING]} PROMISING · "
        f"{counts[VERDICT_WATCH]} WATCH · {counts[VERDICT_AVOID]} AVOID"
    )
    # Section key -> (title, per-token line groups). Trimming drops whole
    # groups so a token is never half-printed.
    groups: dict[str, list[list[str]]] = {
        "promising": [[_token_line(r)] for r in promising],
        "watch": [[_token_line(r)] for r in watch],
        "flagged": [_flag_groups(r) for r in flagged],
    }
    titles = {
        "promising": f"🟢 PROMISING ({len(promising)})",
        "watch": f"🟡 WATCH ({len(watch)})",
        "flagged": f"⛔ Hard-flag catches ({len(flagged)})",
    }
    trimmed = {key: 0 for key in groups}

    def render() -> str:
        lines = list(header)
        for key in ("promising", "watch", "flagged"):
            if not groups[key] and not trimmed[key]:
                continue
            lines.append(titles[key])
            for group in groups[key]:
                lines.extend(group)
            if trimmed[key]:
                lines.append(f"… and {trimmed[key]} more — see the full report")
            lines.append("")
        lines.append(summary)
        return "\n".join(lines)

    text = render()
    while len(text) > _BRIEF_TARGET_CHARS:
        for key in ("watch", "promising", "flagged"):  # lowest value first
            if groups[key]:
                groups[key].pop()
                trimmed[key] += 1
                break
        else:
            # Nothing left to trim (one pathological entry): hard-cut on
            # a line boundary so the message stays sendable.
            cut = text.rfind("\n", 0, TELEGRAM_MAX_CHARS - 1)
            return text[: cut if cut > 0 else TELEGRAM_MAX_CHARS - 1] + "…"
        text = render()
    return text


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------

class TelegramNotifier:
    """Posts briefs to one Telegram chat. `send_brief` NEVER raises."""

    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        *,
        transport: Transport | None = None,
        timeout_seconds: float = 10.0,
        max_attempts: int = 2,
    ) -> None:
        self._bot_token = bot_token
        self._chat_id = str(chat_id)
        self._transport = transport or self._http_transport
        self._timeout = timeout_seconds
        self._max_attempts = max(1, max_attempts)

    @property
    def chat_id(self) -> str:
        return self._chat_id

    def _redact(self, text: str) -> str:
        """Strip the bot token from any string before it can be logged."""
        return text.replace(self._bot_token, "***") if self._bot_token else text

    # -- transport -----------------------------------------------------------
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
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as resp:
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
            raise NotifyError(message, status=exc.code) from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            reason = exc.reason if isinstance(exc, urllib.error.URLError) else str(exc)
            raise NotifyError(f"Telegram network error: {reason}") from exc

    # -- sending ---------------------------------------------------------------
    def send_brief(self, text: str) -> bool:
        """Deliver one brief. Returns True on success, False on failure.

        At most one retry, and only for transient failures (network
        errors, 429, 5xx). Every failure is logged with a redacted
        reason; this method never raises, so a dead Telegram can never
        disturb the watch loop beyond the bounded request timeout.
        """
        payload = {
            "chat_id": self._chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        for attempt in range(1, self._max_attempts + 1):
            try:
                result = self._transport("sendMessage", payload)
                if isinstance(result, dict) and result.get("ok"):
                    LOGGER.info(
                        "telegram_brief_sent", chat_id=self._chat_id, chars=len(text)
                    )
                    return True
                description = (
                    result.get("description") if isinstance(result, dict) else None
                )
                status = result.get("error_code") if isinstance(result, dict) else None
                raise NotifyError(
                    "Telegram API refused the message: "
                    + (str(description) if description else "ok=false, no description"),
                    status=status if isinstance(status, int) else None,
                )
            except NotifyError as exc:
                transient = exc.status is None or exc.status == 429 or exc.status >= 500
                if transient and attempt < self._max_attempts:
                    LOGGER.warn(
                        "telegram_brief_retry",
                        attempt=attempt,
                        reason=self._redact(str(exc)),
                    )
                    continue
                LOGGER.warn("telegram_brief_failed", reason=self._redact(str(exc)))
                return False
            except Exception as exc:  # injected transport / unexpected: isolate
                LOGGER.warn(
                    "telegram_brief_failed",
                    reason=self._redact(f"{type(exc).__name__}: {exc}"),
                )
                return False
        return False


def build_notifier(*, transport: Transport | None = None) -> TelegramNotifier | None:
    """The notifier configured by the environment, or None when off.

    Both SCOUT_TELEGRAM_BOT_TOKEN and SCOUT_TELEGRAM_CHAT_ID must be set
    (non-empty); if either is missing, delivery is disabled and that is
    not an error.
    """
    token = (os.environ.get("SCOUT_TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.environ.get("SCOUT_TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        return None
    return TelegramNotifier(token, chat_id, transport=transport)
