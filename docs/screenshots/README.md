# Screenshots

Real output from live CoinGecko data (scans of 3 Dec 2026), rendered by the
agent's own report generator — no mock-ups.

- `index-established.png` — scan dashboard for the established-pool screen:
  7 PROMISING · 2 WATCH · 1 AVOID out of 10 audited pools.
- `report-cate-promising.png` — a PROMISING due-diligence report (CATE,
  96.5/100): at-a-glance metrics, per-rule breakdown, full provenance.
- `report-trump-hard-flag.png` — the same rule set capping a famous,
  deep-liquidity token (OFFICIAL TRUMP) at AVOID: one wallet holds 70.6%
  of supply, and a hard flag overrides its 65.0 points.
- `index-new-pools.png` — the newest-pools scan: brand-new launches score
  very differently, which is exactly what the tool is for.

Regenerate any report with `python3 scout.py scan --mode live` (newest
pools) or `python3 scout.py scan --mode live --source established`.
