"""Command-line interface.

Usage:
  python -m long_tail_scout.cli scan --mode fixture [--report-dir reports]
  python -m long_tail_scout.cli scan --mode live    [--report-dir reports]
  python -m long_tail_scout.cli watch --mode live   [--interval 900]
  python -m long_tail_scout.cli check <mint-address> [--mode live]
  python -m long_tail_scout.cli mcp [--mode live]
  python -m long_tail_scout.cli bot [--mode live]

`scan` runs one due-diligence pass and exits. `watch` runs the autonomous
loop. `check` runs the full pipeline for ONE token (a mint or pool
address): scored report files plus a terminal summary. Fixture mode works
offline with no API key (synthetic test data); live mode requires
COINGECKO_API_KEY (see .env.example).

`--source` picks the population a scan audits (same scoring either way):
- `new` (default): the newest Solana pools — the riskiest slice of the market.
- `established`: pools passing the established screen (reserve >= $100k,
  24h volume >= $10k, age >= 24h) selected from the CoinGecko megafilter
  surface.

`mcp` runs the Scout as an MCP server over stdio (JSON-RPC): other agents
can call scan_new_pools / scan_established / check_token. See mcp_server.py.

`watch --notify` additionally posts a Telegram brief after any cycle that
finds something worth sending (a PROMISING/WATCH verdict or a hard-flag
catch). Delivery needs SCOUT_TELEGRAM_BOT_TOKEN + SCOUT_TELEGRAM_CHAT_ID
in the environment; their presence alone also enables it. See notify.py.

`bot` runs the zero-install surface: a long-polling Telegram bot. Anyone
can paste a token address into the chat and get the `check` verdict back
as a message; `/scan` answers with the watch brief. It needs
SCOUT_TELEGRAM_BOT_TOKEN (plus the CoinGecko key in live mode);
SCOUT_TELEGRAM_ALLOWED_CHATS optionally restricts who may use it.
Fixture mode is the offline demo path. See bot.py.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import SOURCES, build_adapter, check_candidate, run_loop, run_scan
from .config import load_config
from .errors import ScoutError
from .notify import build_notifier
from .report import write_reports

DEFAULT_FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"

# --limit is validated against the same 1-50 range the MCP tools declare,
# and --interval has a floor so watch mode can never busy-spin against the
# API (audit round 3, R3-03/R3-05). Out-of-range values are clean exit-2
# errors, never silent slice/pacing semantics.
LIMIT_MIN, LIMIT_MAX = 1, 50
MIN_INTERVAL_SECONDS = 10


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="long-tail-scout", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub_parsers = {}
    for name in ("scan", "watch"):
        p = sub.add_parser(name)
        sub_parsers[name] = p
        p.add_argument("--mode", choices=("fixture", "live"), default="fixture")
        p.add_argument(
            "--source",
            choices=SOURCES,
            default="new",
            help="pool population to audit: newest pools, or the established screen",
        )
        p.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
        p.add_argument("--report-dir", type=Path, default=None)
        p.add_argument("--limit", type=int, default=None, help="max pools per scan")
        p.add_argument("--interval", type=int, default=None, help="loop interval seconds (watch)")

    sub_parsers["watch"].add_argument(
        "--notify",
        action="store_true",
        help="post a Telegram brief after watch cycles that find something worth "
        "sending (needs SCOUT_TELEGRAM_BOT_TOKEN + SCOUT_TELEGRAM_CHAT_ID; "
        "their presence in the environment also enables it)",
    )

    pc = sub.add_parser("check", help="full due-diligence report for ONE token")
    pc.add_argument("address", help="Solana token mint address (or a pool address in fixture data)")
    pc.add_argument("--mode", choices=("fixture", "live"), default="fixture")
    pc.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    pc.add_argument("--report-dir", type=Path, default=None)

    pm = sub.add_parser("mcp", help="run as an MCP server over stdio (JSON-RPC)")
    pm.add_argument("--mode", choices=("fixture", "live"), default="fixture")
    pm.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)

    pb = sub.add_parser(
        "bot", help="run as a Telegram bot (paste an address, get the verdict)"
    )
    pb.add_argument("--mode", choices=("fixture", "live"), default="fixture")
    pb.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)

    args = parser.parse_args(argv)
    limit = getattr(args, "limit", None)
    if limit is not None and not LIMIT_MIN <= limit <= LIMIT_MAX:
        print(
            f"error: --limit must be between {LIMIT_MIN} and {LIMIT_MAX} (got {limit})",
            file=sys.stderr,
        )
        return 2
    interval = getattr(args, "interval", None)
    if interval is not None and interval < MIN_INTERVAL_SECONDS:
        print(
            f"error: --interval must be at least {MIN_INTERVAL_SECONDS} seconds "
            f"(got {interval})",
            file=sys.stderr,
        )
        return 2
    config = load_config()
    if getattr(args, "report_dir", None) is not None:
        config = _with(config, report_dir=args.report_dir)
    if getattr(args, "limit", None) is not None:
        config = _with(config, max_pools_per_scan=args.limit)
    if getattr(args, "interval", None) is not None:
        config = _with(config, interval_seconds=args.interval)

    try:
        if args.command == "mcp":
            from .mcp_server import run_server

            return run_server(args.mode, config, args.fixtures)
        adapter = build_adapter(args.mode, config, args.fixtures)
        if args.command == "bot":
            from .bot import build_bot, run_bot

            return run_bot(build_bot(adapter, config))
        if args.command == "scan":
            reports = run_scan(adapter, config, source=args.source)
            for report in reports:
                print(
                    f"{report.score.verdict:9s} {report.score.total:5.1f}  "
                    f"{report.candidate.symbol:10s} -> {report.html_path}"
                )
            print(f"Index: {config.report_dir / 'index.html'}")
        elif args.command == "check":
            _run_check(adapter, config, args.address)
        else:
            notifier = build_notifier()
            if getattr(args, "notify", False) and notifier is None:
                print(
                    "warning: --notify was given but Telegram delivery is not "
                    "configured (set SCOUT_TELEGRAM_BOT_TOKEN and "
                    "SCOUT_TELEGRAM_CHAT_ID); continuing without notifications",
                    file=sys.stderr,
                )
            run_loop(adapter, config, source=args.source, notifier=notifier)
    except ScoutError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def _run_check(adapter, config, address: str) -> None:
    candidate, score = check_candidate(adapter, address)
    reports = write_reports(
        [(candidate, score)],
        config.report_dir,
        mode_label=adapter.mode_label,
        generated_at=adapter.now_iso(),
        source_label="Single-token check",
    )
    report = reports[0]
    print(
        f"{score.verdict:9s} {score.total:5.1f}  "
        f"{candidate.symbol:10s} -> {report.html_path}"
    )
    for flag in score.hard_flags:
        print(f"  hard flag: {flag}")
    if candidate.onchain is not None:
        oc = candidate.onchain
        detail = oc.index_badge() if oc.available else f"unavailable — {oc.error}"
        print(f"  on-chain (Solana RPC, reported only): {detail}")
    print(f"Report (Markdown): {report.md_path}")
    print(f"Index: {config.report_dir / 'index.html'}")


def _with(config, **changes):
    from dataclasses import replace

    return replace(config, **changes)


if __name__ == "__main__":
    raise SystemExit(main())
