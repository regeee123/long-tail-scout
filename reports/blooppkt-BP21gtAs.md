# 🔴 Bloop Pocket (BLOOPPKT) — AVOID

- **Total score:** 0.0 / 100
- **Verdict:** AVOID
- **Why this verdict:** Score 0.0/100, but capped at AVOID by 1 hard flag(s) — a hard flag overrides points.
- **Scan source:** Newest Solana pools (live data)
- **Token (Solana):** `BP21gtAsoM6j4iHpZDfRbLHfaC6ZRiTkoe9oGDnhpump`
- **Pool (Solana):** `Bq3fEynqHxWWwQAv5jehgJa1DJKMdHbV5V2iHiFRWpe3`
- **Report generated:** 2026-12-03T14:12:09Z

## ⛔ Hard flags

- Pool reserve $0 is below the $2,000 viability floor: there is no realistic exit.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** revoked (none)
- **Freeze authority:** revoked (none)
- **Decimals:** 6
- **Total supply (on-chain):** 988,103,462.59 BLOOPPKT
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999803 · read at 2026-12-03T14:11:43Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 0.0 / 25 | top-holder data: data unavailable | The CoinGecko response did not include top-holder data, so this rule scores 0. Missing data is reported, never estimated. |
| Liquidity depth | 0.0 / 20 | pool reserve $0 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 0.0 / 10 | reserve is 0.00% of FDV ($29,070) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 0.0 / 15 | pool reserve: data unavailable | The CoinGecko response did not include pool reserve, so this rule scores 0. Missing data is reported, never estimated. |
| Pool age | 0.0 / 10 | pool age 0.0 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 0.0 / 10 | 12 buys vs 0 sells (100% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 0.0 / 10 | OHLCV data: data unavailable | The CoinGecko response did not include OHLCV data, so this rule scores 0. Missing data is reported, never estimated. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:11:43Z |
| fdv_usd | `/onchain/networks/solana/tokens/BP21gtAsoM6j4iHpZDfRbLHfaC6ZRiTkoe9oGDnhpump` | 2026-12-03T14:11:43Z |
| pool_created_at | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:11:43Z |
| price_usd | `/onchain/networks/solana/tokens/BP21gtAsoM6j4iHpZDfRbLHfaC6ZRiTkoe9oGDnhpump` | 2026-12-03T14:11:43Z |
| reserve_usd | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:11:43Z |
| sells_h24 | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:11:43Z |
| total_supply | `/onchain/networks/solana/tokens/BP21gtAsoM6j4iHpZDfRbLHfaC6ZRiTkoe9oGDnhpump` | 2026-12-03T14:11:43Z |
| volume_h24_usd | `/onchain/networks/solana/new_pools?page=1` | 2026-12-03T14:11:43Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
