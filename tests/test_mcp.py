"""MCP server self-test: spawn `scout.py mcp` over stdio, speak JSON-RPC.

Covers initialize, tools/list, tools/call (check_token happy path + error
path), and ping. Fixture mode: fully offline, deterministic.
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"


def _solpup_mint():
    pools = json.loads((FIXTURES / "new_pools.json").read_text(encoding="utf-8"))["data"]
    return pools[0]["relationships"]["base_token"]["data"]["id"].replace("solana_", "")


def _run_session(messages):
    proc = subprocess.run(
        [sys.executable, str(REPO / "scout.py"), "mcp", "--mode", "fixture"],
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        capture_output=True, text=True, cwd=REPO, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    # Every stdout line must be a JSON-RPC frame (logs belong on stderr).
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


class McpServerTests(unittest.TestCase):
    def test_full_session(self):
        mint = _solpup_mint()
        responses = _run_session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "self-test", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "check_token", "arguments": {"address": mint}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "check_token",
                        "arguments": {"address": "UnknownToken111111111111111111111111111111"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "ping"},
        ])
        by_id = {r["id"]: r for r in responses}
        self.assertEqual(set(by_id), {1, 2, 3, 4, 5})  # notification unanswered

        init = by_id[1]["result"]
        self.assertEqual(init["serverInfo"]["name"], "long-tail-scout")
        self.assertEqual(init["protocolVersion"], "2024-11-05")

        tools = [t["name"] for t in by_id[2]["result"]["tools"]]
        self.assertEqual(tools, ["scan_new_pools", "scan_established", "check_token"])

        call = by_id[3]["result"]
        self.assertFalse(call["isError"])
        payload = call["structuredContent"]
        self.assertEqual(payload["symbol"], "SOLPUP")
        self.assertEqual(payload["verdict"], "PROMISING")
        self.assertEqual(payload["score"], 100.0)
        self.assertIn("top1_pct", payload["metrics"])
        self.assertFalse(payload["onchain_verification"]["available"])  # fixture: disclosed skip
        self.assertIn("fixture mode", payload["onchain_verification"]["error"])
        self.assertIn("On-chain verification (Solana RPC)", payload["report_markdown"])

        failed = by_id[4]["result"]
        self.assertTrue(failed["isError"])
        self.assertIn("not in the fixture pool sets", failed["content"][0]["text"])

        self.assertEqual(by_id[5]["result"], {})

    def test_scan_tool_returns_structured_tokens(self):
        responses = _run_session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "scan_new_pools", "arguments": {"limit": 2}}},
        ])
        by_id = {r["id"]: r for r in responses}
        payload = by_id[2]["result"]["structuredContent"]
        self.assertEqual(payload["source"], "new")
        self.assertEqual(len(payload["tokens"]), 2)
        verdicts = {t["symbol"]: t["verdict"] for t in payload["tokens"]}
        self.assertEqual(verdicts.get("SOLPUP"), "PROMISING")
        for token in payload["tokens"]:
            self.assertTrue(Path(token["report_html"]).is_file())

    def test_unknown_method_gets_jsonrpc_error(self):
        responses = _run_session([
            {"jsonrpc": "2.0", "id": 9, "method": "resources/list"},
        ])
        self.assertEqual(responses[0]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
