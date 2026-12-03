# 🟡 MoonCat (MOONCAT) — WATCH

> ⚠️ **OFFLINE FIXTURE MODE — this report was generated from synthetic test data in the repo's fixtures/ folder. It is NOT live market data.**

- **Total score:** 55.7 / 100
- **Verdict:** WATCH
- **Why this verdict:** Score 55.7/100 sits in the 45–69 WATCH band: no hard flags, but not enough strength for PROMISING.
- **Scan source:** Newest Solana pools (fixture data)
- **Token (Solana):** `MoonCatToken111111111111111111111111111111`
- **Pool (Solana):** `MoonCatPool1111111111111111111111111111111`
- **Report generated:** 2026-12-03T13:42:22Z

## Cross-checks

- Cross-check: this pool also appears in the CoinGecko megafilter result set for Solana (/onchain/pools/megafilter) in this scan.

## On-chain verification (Solana RPC)

Unavailable for this token: skipped in fixture mode — offline synthetic data makes no network reads. The score above does not depend on this layer.

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 11.4 / 25 | top-10 holders control 49.5% of supply; largest wallet 14.5% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 3.0 / 20 | pool reserve $42,000 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 4.1 / 10 | reserve is 4.67% of FDV ($900,000) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $95,000 = 2.26x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 6.2 / 10 | pool age 45.4 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 9.6 / 10 | 380 buys vs 480 sells (44% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 6.4 / 10 | price is 38.0% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| fdv_usd | `fixture:tokens/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| holder_count_sampled | `fixture:holders/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| market_cap_usd | `fixture:tokens/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| max_drawdown_24h_pct | `fixture:ohlcv/MoonCatPool1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| pool_created_at | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| price_usd | `fixture:tokens/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| reserve_usd | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| sells_h24 | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| top10_pct | `fixture:holders/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| top1_pct | `fixture:holders/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| total_supply | `fixture:tokens/MoonCatToken111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| volume_h24_usd | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
