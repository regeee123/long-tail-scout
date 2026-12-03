# 🔴 You guys are getting paid? (GETPAID) — AVOID

- **Total score:** 35.0 / 100
- **Verdict:** AVOID
- **Why this verdict:** Score 35.0/100, but capped at AVOID by 1 hard flag(s) — a hard flag overrides points.
- **Scan source:** Newest Solana pools (live data)
- **Token (Solana):** `D21StxhcrCBJSoHqpiVSxWjMKVmJFBZYzbYz2QyZpump`
- **Pool (Solana):** `CPFCP3TtYDrPVWrTtfEMEJCar96coUgMN546hQRqsbqM`
- **Report generated:** 2026-12-03T14:12:09Z

## ⛔ Hard flags

- Pool reserve $1,007.80 is below the $2,000 viability floor: there is no realistic exit.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** revoked (none)
- **Freeze authority:** revoked (none)
- **Decimals:** 6
- **Total supply (on-chain):** 2,000,000,000 GETPAID
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999925 · read at 2026-12-03T14:12:09Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 0.0 / 25 | top-holder data: data unavailable | The CoinGecko response did not include top-holder data, so this rule scores 0. Missing data is reported, never estimated. |
| Liquidity depth | 0.0 / 20 | pool reserve $1,008 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 10.0 / 10 | reserve is 39.57% of FDV ($2,547) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $209 = 0.21x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 0.0 / 10 | pool age 0.0 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 12 buys vs 11 sells (52% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 0.0 / 10 | OHLCV data: data unavailable | The CoinGecko response did not include OHLCV data, so this rule scores 0. Missing data is reported, never estimated. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:12:05Z |
| fdv_usd | `/onchain/networks/solana/tokens/D21StxhcrCBJSoHqpiVSxWjMKVmJFBZYzbYz2QyZpump` | 2026-12-03T14:12:05Z |
| pool_created_at | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:12:05Z |
| price_usd | `/onchain/networks/solana/tokens/D21StxhcrCBJSoHqpiVSxWjMKVmJFBZYzbYz2QyZpump` | 2026-12-03T14:12:05Z |
| reserve_usd | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:12:05Z |
| sells_h24 | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:12:05Z |
| total_supply | `/onchain/networks/solana/tokens/D21StxhcrCBJSoHqpiVSxWjMKVmJFBZYzbYz2QyZpump` | 2026-12-03T14:12:05Z |
| volume_h24_usd | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:12:05Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
