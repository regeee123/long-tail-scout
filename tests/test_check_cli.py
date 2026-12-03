"""CLI `check` tests: the single-token pipeline end to end (fixture mode)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"


def _fixture_addresses():
    pools = json.loads((FIXTURES / "new_pools.json").read_text(encoding="utf-8"))["data"]
    first = pools[0]
    mint = first["relationships"]["base_token"]["data"]["id"].replace("solana_", "")
    pool = first["attributes"]["address"]
    return mint, pool


MINT, POOL = _fixture_addresses()


def _run_check(address, report_dir):
    return subprocess.run(
        [sys.executable, str(REPO / "scout.py"), "check", address,
         "--mode", "fixture", "--report-dir", report_dir],
        capture_output=True, text=True, cwd=REPO, timeout=60,
    )


class CheckCliTests(unittest.TestCase):
    def test_check_by_mint_writes_scored_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = _run_check(MINT, tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("PROMISING", proc.stdout)
            self.assertIn("100.0", proc.stdout)
            self.assertIn("on-chain (Solana RPC, reported only): unavailable", proc.stdout)
            out = Path(tmp)
            md_files = [p for p in out.glob("*.md") if p.name != "watchlist.md"]
            self.assertEqual(len(md_files), 1)
            md = md_files[0].read_text(encoding="utf-8")
            self.assertIn("## On-chain verification (Solana RPC)", md)
            self.assertIn("skipped in fixture mode", md)
            self.assertIn("Single-token check", md)
            self.assertTrue((out / "index.html").is_file())

    def test_check_by_pool_address_finds_same_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = _run_check(POOL, tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("PROMISING", proc.stdout)

    def test_check_unknown_address_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = _run_check("UnknownToken111111111111111111111111111111", tmp)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("not in the fixture pool sets", proc.stderr)


if __name__ == "__main__":
    unittest.main()
