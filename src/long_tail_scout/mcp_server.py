"""MCP surface: the Scout as tools other AI agents can call.

`python3 scout.py mcp --mode live` runs a minimal Model Context Protocol
server over stdio (newline-delimited JSON-RPC 2.0, standard library only).
It implements the MCP lifecycle closely enough for a standard MCP client:
`initialize`, `notifications/initialized`, `ping`, `tools/list`,
`tools/call`.

Tools:
- `scan_new_pools`    — audit the newest Solana pools (the `new` source).
- `scan_established`  — audit pools passing the established screen.
- `check_token`       — one mint address -> its full scored report as
                        structured JSON (score, verdict, per-rule breakdown,
                        metric provenance, on-chain verification).

For the AI Agents track this is the point of the exercise: the Scout is not
only an agent, it is a service other agents can hire. A research agent that
cannot read holder tables itself can call `check_token` and get a verdict
whose every number traces to a CoinGecko endpoint or a Solana RPC read.

Live mode takes the CoinGecko key from the environment exactly like the CLI
(COINGECKO_API_KEY — see config.py); fixture mode runs fully offline on the
repo's synthetic fixture data. All logging goes to stderr so stdout carries
nothing but JSON-RPC frames.
"""

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

from . import __version__
from .agent import SOURCE_ESTABLISHED, SOURCE_NEW, build_adapter, check_candidate, run_scan
from .config import Config
from .errors import ScoutError
from .logging_util import LOGGER
from .models import ScoreResult, TokenCandidate
from .report import render_token_markdown
from .solana_rpc import build_verifier

PROTOCOL_VERSION = "2024-11-05"

# The tools' input schemas declare `limit` as an integer in this range; the
# server enforces exactly that contract (audit round 3, R3-01/R3-03).
LIMIT_MIN = 1
LIMIT_MAX = 50

TOOLS: list[dict[str, Any]] = [
    {
        "name": "scan_new_pools",
        "description": (
            "Audit the newest Solana pools with Long Tail Scout: score each "
            "token 0-100 with a transparent rule set (holder concentration, "
            "liquidity, turnover, age, flow, price stability), apply hard "
            "flags, and verify each mint directly against the Solana "
            "blockchain. Returns one structured result per token."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "minimum": LIMIT_MIN,
                    "maximum": LIMIT_MAX,
                    "description": "Max pools to audit (default: server config, 10).",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "scan_established",
        "description": (
            "Audit established Solana pools — those passing the published "
            "screen on the CoinGecko megafilter surface (reserve >= $100k, "
            "24h volume >= $10k, pool age >= 24h) — with exactly the same "
            "scoring rules and on-chain verification as scan_new_pools."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "minimum": LIMIT_MIN,
                    "maximum": LIMIT_MAX,
                    "description": "Max pools to audit (default: server config, 10).",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "check_token",
        "description": (
            "Full due-diligence report for ONE Solana token mint: CoinGecko "
            "data picture, 0-100 score with per-rule breakdown and metric "
            "provenance, hard flags, and a direct Solana JSON-RPC "
            "verification of the mint (mint/freeze authority, supply, "
            "largest accounts). The on-chain facts are reported signals, "
            "not score inputs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "address": {
                    "type": "string",
                    "description": "The Solana token mint address (base58).",
                }
            },
            "required": ["address"],
            "additionalProperties": False,
        },
    },
]


def report_dict(candidate: TokenCandidate, score: ScoreResult) -> dict[str, Any]:
    """The full scored report as structured JSON (the MCP result shape)."""
    return {
        "token_address": candidate.token_address,
        "pool_address": candidate.pool_address,
        "name": candidate.name,
        "symbol": candidate.symbol,
        "score": score.total,
        "verdict": score.verdict,
        "hard_flags": list(score.hard_flags),
        "rules": [
            {
                "rule_id": r.rule_id,
                "title": r.title,
                "points": r.points,
                "max_points": r.max_points,
                "observed": r.observed,
                "explanation": r.explanation,
                "sources": list(r.sources),
            }
            for r in score.rules
        ],
        "metrics": {
            key: {
                "value": metric.value,
                "endpoint": metric.endpoint,
                "fetched_at": metric.fetched_at,
            }
            for key, metric in sorted(candidate.metrics.items())
        },
        "notes": list(candidate.notes),
        "onchain_verification": (
            candidate.onchain.to_dict() if candidate.onchain is not None else None
        ),
    }


class _ToolFailure(Exception):
    """A tool call failed in a way the caller should see (isError result)."""


class _InvalidParams(Exception):
    """Wrong-shaped JSON-RPC params/arguments: answered with -32602."""


def _validated_limit(raw: object) -> int | None:
    """The tools' declared `limit` contract: an integer in [LIMIT_MIN, LIMIT_MAX].

    Anything else — a string, a bool, a non-integral number, an
    out-of-range integer — raises _InvalidParams (-32602), never a silent
    coercion or slice (audit round 3, R3-01/R3-03). An absent limit is
    fine and means "use the server config".
    """
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise _InvalidParams(
            f"invalid 'limit': expected an integer {LIMIT_MIN}-{LIMIT_MAX}, got {raw!r}"
        )
    if isinstance(raw, float) and raw.is_integer():
        raw = int(raw)
    if not isinstance(raw, int):
        raise _InvalidParams(
            f"invalid 'limit': expected an integer {LIMIT_MIN}-{LIMIT_MAX}, got {raw!r}"
        )
    if not LIMIT_MIN <= raw <= LIMIT_MAX:
        raise _InvalidParams(
            f"invalid 'limit': {raw} is outside the declared range {LIMIT_MIN}-{LIMIT_MAX}"
        )
    return raw


class McpServer:
    def __init__(self, mode: str, config: Config, fixtures_dir: Path) -> None:
        self._mode = mode
        self._config = config
        self._adapter = build_adapter(mode, config, fixtures_dir)
        self._verifier = build_verifier(self._adapter.mode_label)

    # -- JSON-RPC plumbing ---------------------------------------------------
    def handle(self, message: dict) -> dict | None:
        """One parsed JSON-RPC message in, one response dict (or None) out.

        No single frame may kill the server (audit round 3, R3-01):
        wrong-shaped params/arguments are protocol errors (-32602), tool
        failures are isError results, ScoutErrors are -32000, and any
        unexpected exception becomes a -32603 internal error — the caller
        gets a well-formed frame and the loop keeps serving either way.
        """
        method = message.get("method")
        msg_id = message.get("id")
        if method is None:
            return self._error(msg_id, -32600, "invalid request: missing method")
        if msg_id is None:  # notification — never answered
            return None
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return self._error(msg_id, -32602, "invalid params: expected an object")
        try:
            if method == "initialize":
                result = self._initialize(params)
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                result = self._call_tool(params)
            else:
                return self._error(msg_id, -32601, f"method not found: {method}")
        except _InvalidParams as exc:
            return self._error(msg_id, -32602, str(exc))
        except _ToolFailure as exc:
            result = {
                "content": [{"type": "text", "text": str(exc)}],
                "isError": True,
            }
        except ScoutError as exc:
            return self._error(msg_id, -32000, str(exc))
        except Exception as exc:  # one bad frame must never end the server
            LOGGER.error("mcp_internal_error", method=method, error=str(exc))
            return self._error(msg_id, -32603, "internal error")
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    @staticmethod
    def _error(msg_id: Any, code: int, message: str) -> dict:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}

    def _initialize(self, params: dict) -> dict:
        requested = params.get("protocolVersion")
        return {
            "protocolVersion": requested if isinstance(requested, str) else PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "long-tail-scout", "version": __version__},
        }

    # -- tools -----------------------------------------------------------------
    def _call_tool(self, params: dict) -> dict:
        name = params.get("name")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise _InvalidParams("invalid arguments: expected an object")
        if name == "scan_new_pools":
            payload = self._scan(SOURCE_NEW, arguments)
        elif name == "scan_established":
            payload = self._scan(SOURCE_ESTABLISHED, arguments)
        elif name == "check_token":
            payload = self._check_token(arguments)
        else:
            raise _ToolFailure(f"unknown tool: {name}")
        return {
            "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
            "structuredContent": payload,
            "isError": False,
        }

    def _scan(self, source: str, arguments: dict) -> dict:
        config = self._config
        limit = _validated_limit(arguments.get("limit"))
        if limit is not None:
            config = replace(config, max_pools_per_scan=limit)
        # Each MCP scan writes its HTML/Markdown reports to a fresh temp dir
        # so tool calls never clobber a CLI report folder (or each other).
        report_dir = Path(tempfile.mkdtemp(prefix=f"scout-mcp-{source}-"))
        config = replace(config, report_dir=report_dir)
        reports = run_scan(self._adapter, config, source=source)
        tokens = []
        for report in reports:
            entry = report_dict(report.candidate, report.score)
            entry["report_html"] = str(report.html_path)
            entry["report_markdown"] = str(report.md_path)
            tokens.append(entry)
        return {
            "source": source,
            "mode": self._adapter.mode_label,
            "report_dir": str(report_dir),
            "index_html": str(report_dir / "index.html"),
            "tokens": tokens,
        }

    def _check_token(self, arguments: dict) -> dict:
        address = str(arguments.get("address") or "").strip()
        if not address:
            raise _ToolFailure("check_token requires a non-empty 'address' argument")
        try:
            # Same shared core as the CLI `check` command (agent.check_candidate).
            candidate, score = check_candidate(
                self._adapter, address, verifier=self._verifier
            )
        except ScoutError as exc:
            raise _ToolFailure(str(exc)) from exc
        payload = report_dict(candidate, score)
        payload["report_markdown"] = render_token_markdown(
            candidate,
            score,
            mode_label=self._adapter.mode_label,
            generated_at=candidate.onchain.fetched_at
            if candidate.onchain
            else "",
            source_label="Single-token check (MCP check_token)",
        )
        return payload


def run_server(mode: str, config: Config, fixtures_dir: Path) -> int:
    """Serve MCP over stdio until stdin closes. Logs go to stderr only."""
    LOGGER._stream = sys.stderr  # stdout is reserved for JSON-RPC frames
    server = McpServer(mode, config, fixtures_dir)
    LOGGER.info("mcp_server_started", mode=mode, transport="stdio")
    out = sys.stdout
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = McpServer._error(None, -32700, "parse error")
            out.write(json.dumps(response) + "\n")
            out.flush()
            continue
        if not isinstance(message, dict):
            response = McpServer._error(None, -32600, "invalid request")
            out.write(json.dumps(response) + "\n")
            out.flush()
            continue
        try:
            response = server.handle(message)
        except Exception as exc:  # last-resort guard: handle() already
            # converts dispatch errors to -32603; if anything escapes it
            # anyway, answer -32603 and keep serving (audit round 3, R3-01).
            LOGGER.error("mcp_internal_error", error=str(exc))
            response = McpServer._error(None, -32603, "internal error")
        if response is not None:
            out.write(json.dumps(response) + "\n")
            out.flush()
    LOGGER.info("mcp_server_stopped")
    return 0
