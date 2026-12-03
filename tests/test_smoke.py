"""End-to-end smoke tests through the real CLI entry point."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


class SmokeTests(unittest.TestCase):
    def test_fixture_scan_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(REPO / "scout.py"), "scan", "--mode", "fixture",
                 "--report-dir", tmp],
                capture_output=True, text=True, cwd=REPO, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("PROMISING", proc.stdout)
            self.assertIn("AVOID", proc.stdout)
            out = Path(tmp)
            self.assertTrue((out / "index.html").is_file())
            self.assertTrue((out / "watchlist.md").is_file())
            # Megafilter cross-check must be visible in the product, not just logs:
            # SOLPUP is in the megafilter fixture set, RUGLET is not.
            solpup_md = next(out.glob("solpup-*.md")).read_text(encoding="utf-8")
            ruglet_md = next(out.glob("ruglet-*.md")).read_text(encoding="utf-8")
            self.assertIn("megafilter", solpup_md)
            self.assertNotIn("megafilter", ruglet_md)

    def test_live_mode_without_key_fails_with_clear_message(self):
        import os

        env = {k: v for k, v in os.environ.items() if k != "COINGECKO_API_KEY"}
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(REPO / "scout.py"), "scan", "--mode", "live",
                 "--report-dir", tmp],
                capture_output=True, text=True, cwd="/tmp", timeout=60, env=env,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("COINGECKO_API_KEY", proc.stderr)


if __name__ == "__main__":
    unittest.main()
