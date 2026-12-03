"""Regression tests for audit round 3 (AUDIT-R3.md, defects R3-01..R3-09).

Each test reproduces the audit's original failing input and locks the
fixed behaviour: the MCP server cannot be killed by one bad frame, limit
and interval are validated instead of silently reinterpreted, output-path
OS errors are clean exit-2 errors, the RPC cross-check fails closed on
impossible shares, the signal handler performs no I/O, and the empty
`check` address is rejected explicitly. (R3-02 concerned the demo video,
not this repo's code; R3-08 is locked by the architecture-completeness
test below.)
"""

import io
import json
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"
sys.path.insert(0, str(REPO / "src"))

from long_tail_scout.agent import _Stopper, build_adapter, check_candidate  # noqa: E402
from long_tail_scout.config import Config  # noqa: E402
from long_tail_scout.errors import ScoutError  # noqa: E402
from long_tail_scout.logging_util import LOGGER  # noqa: E402
from long_tail_scout.mcp_server import McpServer  # noqa: E402
from long_tail_scout.models import TokenCandidate  # noqa: E402
from long_tail_scout.report import write_reports  # noqa: E402
from long_tail_scout.solana_rpc import MintVerifier, SolanaRpcClient  # noqa: E402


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


def _run_cli(*argv: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(REPO / "scout.py"), *argv],
        capture_output=True, text=True, cwd=REPO, timeout=timeout,
    )


def _mcp_session(messages, timeout: int = 60):
    proc = subprocess.run(
        [sys.executable, str(REPO / "scout.py"), "mcp", "--mode", "fixture"],
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        capture_output=True, text=True, cwd=REPO, timeout=timeout,
    )
    frames = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    return proc, frames


def _server() -> McpServer:
    return McpServer("fixture", _config(Path(tempfile.mkdtemp())), FIXTURES)


def _call(server: McpServer, msg_id: int, name: str, arguments) -> dict:
    return server.handle(
        {"jsonrpc": "2.0", "id": msg_id, "method": "tools/call",
         "params": {"name": name, "arguments": arguments}}
    )


class R301McpHardeningTests(unittest.TestCase):
    def test_shared_session_survives_all_four_audit_killers(self):
        proc, frames = _mcp_session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            # Killer 1: params as a list on initialize.
            {"jsonrpc": "2.0", "id": 7, "method": "initialize", "params": [1, 2, 3]},
            # Killer 2: params as a string on tools/call.
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": "x"},
            # Killer 3: arguments as a list on check_token.
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call",
             "params": {"name": "check_token", "arguments": [1, 2]}},
            # Killer 4: limit of the wrong type on scan_new_pools.
            {"jsonrpc": "2.0", "id": 11, "method": "tools/call",
             "params": {"name": "scan_new_pools", "arguments": {"limit": "abc"}}},
            # The server must still be alive for later requests.
            {"jsonrpc": "2.0", "id": 12, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 99, "method": "ping"},
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        by_id = {f["id"]: f for f in frames}
        self.assertEqual(set(by_id), {1, 7, 9, 10, 11, 12, 99})
        for killer_id in (7, 9, 10, 11):
            self.assertEqual(by_id[killer_id]["error"]["code"], -32602,
                             f"id {killer_id}: {by_id[killer_id]}")
        self.assertEqual(len(by_id[12]["result"]["tools"]), 3)
        self.assertEqual(by_id[99]["result"], {})

    def test_non_dict_params_rejected_but_absent_params_fine(self):
        server = _server()
        for bad in ([1, 2, 3], "x", 42, True):
            resp = server.handle({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": bad})
            self.assertEqual(resp["error"]["code"], -32602, f"params={bad!r}")
        resp = server.handle({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertEqual(resp["result"], {})

    def test_unexpected_dispatch_error_becomes_32603_and_server_survives(self):
        server = _server()

        def boom(params):
            raise RuntimeError("kaboom")

        server._initialize = boom  # simulate an unforeseen internal failure
        resp = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(resp["error"]["code"], -32603)
        resp = server.handle({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertEqual(resp["result"], {})


class R303LimitValidationTests(unittest.TestCase):
    def test_mcp_limit_matrix(self):
        server = _server()
        for bad in ("abc", "3", True, 2.9, -5, 0, 51, 999999999):
            resp = _call(server, 1, "scan_new_pools", {"limit": bad})
            self.assertEqual(resp["error"]["code"], -32602, f"limit={bad!r}: {resp}")
        for good in (2, 2.0):  # integral floats coerce; everything else must not
            resp = _call(server, 2, "scan_new_pools", {"limit": good})
            self.assertNotIn("error", resp)
            self.assertEqual(len(resp["result"]["structuredContent"]["tokens"]), 2)

    def test_cli_limit_out_of_range_exits_2(self):
        for bad in ("-1", "0", "51", "999999"):
            proc = _run_cli("scan", "--mode", "fixture", "--limit", bad,
                            "--report-dir", tempfile.mkdtemp())
            self.assertEqual(proc.returncode, 2, f"--limit {bad}: {proc.stdout} {proc.stderr}")
            self.assertIn("--limit must be between 1 and 50", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)

    def test_cli_limit_in_range_still_scans(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = _run_cli("scan", "--mode", "fixture", "--limit", "2", "--report-dir", tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.count(" -> "), 2)


class R304ReportDirErrorTests(unittest.TestCase):
    def test_write_reports_converts_oserror_to_scouterror(self):
        with tempfile.TemporaryDirectory() as tmp:
            afile = Path(tmp) / "afile"
            afile.write_text("not a directory", encoding="utf-8")
            with self.assertRaises(ScoutError) as ctx:
                write_reports([], afile, mode_label="fixture", generated_at="2026-12-03T00:00:00Z")
            self.assertIn("cannot write reports to", str(ctx.exception))

    def test_cli_report_dir_pointing_at_file_exits_2_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            afile = Path(tmp) / "afile"
            afile.write_text("not a directory", encoding="utf-8")
            proc = _run_cli("scan", "--mode", "fixture", "--report-dir", str(afile))
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("error: cannot write reports to", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)


class R305IntervalValidationTests(unittest.TestCase):
    def test_cli_interval_below_floor_exits_2_immediately(self):
        for bad in ("0", "-5", "5"):
            proc = _run_cli("watch", "--mode", "fixture", "--interval", bad,
                            "--report-dir", tempfile.mkdtemp(), timeout=20)
            self.assertEqual(proc.returncode, 2, f"--interval {bad}")
            self.assertIn("--interval must be at least 10 seconds", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)


class R306RpcPlausibilityTests(unittest.TestCase):
    MINT = "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN"

    def _verify(self, largest, supply="1000000000000", decimals=6):
        def transport(method, params):
            if method == "getAccountInfo":
                return {"context": {"slot": 1}, "value": {"data": {"parsed": {
                    "type": "mint",
                    "info": {"decimals": decimals, "supply": supply,
                             "mintAuthority": None, "freezeAuthority": None,
                             "isInitialized": True},
                }}}}
            if method == "getTokenLargestAccounts":
                return {"context": {"slot": 2}, "value": largest}
            raise AssertionError(method)

        candidate = TokenCandidate(
            token_address=self.MINT, pool_address="P", name="T", symbol="T"
        )
        return MintVerifier(SolanaRpcClient(transport=transport)).verify(candidate)

    @staticmethod
    def _largest(*ui_amounts):
        return [
            {"address": f"A{i}", "amount": "0", "decimals": 9, "uiAmount": float(v)}
            for i, v in enumerate(ui_amounts)
        ]

    def test_inconsistent_shares_fail_closed_with_disclosure(self):
        # The audit's stub: largest accounts carry uiAmount from a different
        # scale than the mint's reported supply (1,000,000 UI here).
        result = self._verify(self._largest(100_000_000.0, 50_000_000.0))
        self.assertTrue(result.available)  # mint facts still stand
        self.assertIsNone(result.largest_top1_pct)
        self.assertIsNone(result.largest_top10_pct)
        self.assertIn("inconsistent RPC data", result.error)
        self.assertIn("unavailable", result.crosscheck)
        self.assertNotIn("15000", result.crosscheck)

    def test_negative_share_fails_closed(self):
        result = self._verify(self._largest(-5.0))
        self.assertIsNone(result.largest_top1_pct)
        self.assertIn("inconsistent RPC data", result.error)

    def test_share_of_exactly_100_is_plausible(self):
        result = self._verify(self._largest(1_000_000.0))  # supply is 1,000,000 UI
        self.assertEqual(result.largest_top1_pct, 100.0)
        self.assertEqual(result.error, "")


class R307SignalHandlerTests(unittest.TestCase):
    def test_handler_only_sets_the_flag_and_logs_nothing(self):
        stream = io.StringIO()
        original = LOGGER._stream
        LOGGER._stream = stream
        try:
            stopper = _Stopper()
            stopper.request(signal.SIGTERM, None)
        finally:
            LOGGER._stream = original
        self.assertTrue(stopper.stop)
        self.assertEqual(stream.getvalue(), "")  # no I/O from inside the handler

    def test_watch_sigterm_exits_cleanly_and_drops_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "watch.log"
            with open(log_path, "w") as log:
                proc = subprocess.Popen(
                    [sys.executable, str(REPO / "scout.py"), "watch", "--mode", "fixture",
                     "--interval", "10", "--report-dir", str(Path(tmp) / "reports")],
                    stdout=log, stderr=subprocess.STDOUT, cwd=REPO,
                )
                try:
                    deadline = time.monotonic() + 15
                    while "loop_started" not in log_path.read_text():
                        self.assertLess(time.monotonic(), deadline, "watch never started")
                        time.sleep(0.05)
                    time.sleep(0.5)  # SIGTERM lands in/around the first scan
                    proc.send_signal(signal.SIGTERM)
                    rc = proc.wait(timeout=20)
                finally:
                    if proc.poll() is None:
                        proc.kill()
            text = log_path.read_text()
            self.assertEqual(rc, 0)
            self.assertNotIn("reentrant", text)
            self.assertNotIn("token_failed", text)
            self.assertNotIn("Traceback", text)
            self.assertIn("shutdown_requested", text)  # logged after loop exit
            self.assertIn("loop_stopped", text)
            self.assertIn('"tokens": 3', text)  # the in-flight scan kept all tokens


class R308ArchitectureDocsTests(unittest.TestCase):
    def test_every_src_module_is_named_in_readme_architecture(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        section = readme.split("## Architecture", 1)[1].split("\n## ", 1)[0]
        modules = sorted(
            p.name for p in (REPO / "src" / "long_tail_scout").glob("*.py")
            if p.name not in ("__init__.py", "__main__.py")
        )
        self.assertGreaterEqual(len(modules), 10)
        for module in modules:
            self.assertIn(module, section, f"{module} missing from README Architecture")


class R309EmptyCheckAddressTests(unittest.TestCase):
    def test_cli_check_empty_address_exits_2_with_explicit_message(self):
        proc = _run_cli("check", "", "--mode", "fixture")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("non-empty", proc.stderr)
        self.assertNotIn("token  is", proc.stderr)  # the old double-space echo

    def test_check_candidate_rejects_blank_address(self):
        adapter = build_adapter("fixture", _config(Path(tempfile.mkdtemp())), FIXTURES)
        for blank in ("", "   "):
            with self.assertRaises(ScoutError) as ctx:
                check_candidate(adapter, blank)
            self.assertIn("non-empty", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
