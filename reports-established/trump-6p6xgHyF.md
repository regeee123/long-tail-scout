# 🔴 OFFICIAL TRUMP (TRUMP) — AVOID

- **Total score:** 65.0 / 100
- **Verdict:** AVOID
- **Why this verdict:** Score 65.0/100, but capped at AVOID by 1 hard flag(s) — a hard flag overrides points.
- **Scan source:** Established Solana pools (megafilter screen) (live data)
- **Token (Solana):** `6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN`
- **Pool (Solana):** `3C5YE97HADPDxZehYq9Cis8AXr9aNyrUsczKzE1nDbW9`
- **Report generated:** 2026-12-03T14:11:08Z

## ⛔ Hard flags

- Single wallet holds 70.6% of supply (>= 50%): one actor can end this market at will.

## Cross-checks

- Selection: this pool passed the established-pool screen on the CoinGecko megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h volume >= $10k, pool age >= 24h. The screen selects which pools get audited; it awards no score points.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** revoked (none)
- **Freeze authority:** revoked (none)
- **Decimals:** 6
- **Total supply (on-chain):** 999,998,715.59 TRUMP
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999589 · read at 2026-12-03T14:10:57Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 0.0 / 25 | top-10 holders control 87.9% of supply; largest wallet 70.6% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 20.0 / 20 | pool reserve $3,735,105 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 0.0 / 10 | reserve is 0.45% of FDV ($836,004,459) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $3,576,522 = 0.96x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 10.0 / 10 | pool age 16423.3 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 4801 buys vs 5172 sells (48% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 10.0 / 10 | price is 5.7% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:53Z |
| fdv_usd | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN` | 2026-12-03T14:10:53Z |
| holder_count_sampled | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN/top_holders` | 2026-12-03T14:10:53Z |
| market_cap_usd | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN` | 2026-12-03T14:10:53Z |
| max_drawdown_24h_pct | `/onchain/networks/solana/pools/3C5YE97HADPDxZehYq9Cis8AXr9aNyrUsczKzE1nDbW9/ohlcv/hour?aggregate=1&limit=24` | 2026-12-03T14:10:53Z |
| pool_created_at | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:53Z |
| price_usd | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN` | 2026-12-03T14:10:53Z |
| reserve_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:53Z |
| sells_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:53Z |
| top10_pct | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN/top_holders` | 2026-12-03T14:10:53Z |
| top1_pct | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN/top_holders` | 2026-12-03T14:10:53Z |
| total_supply | `/onchain/networks/solana/tokens/6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN` | 2026-12-03T14:10:53Z |
| volume_h24_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:53Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
