# 🔴 RugLet (RUGLET) — AVOID

> ⚠️ **OFFLINE FIXTURE MODE — this report was generated from synthetic test data in the repo's fixtures/ folder. It is NOT live market data.**

- **Total score:** 8.3 / 100
- **Verdict:** AVOID
- **Why this verdict:** Score 8.3/100, but capped at AVOID by 1 hard flag(s) — a hard flag overrides points.
- **Scan source:** Newest Solana pools (fixture data)
- **Token (Solana):** `RugLetToken1111111111111111111111111111111`
- **Pool (Solana):** `RugLetPool11111111111111111111111111111111`
- **Report generated:** 2026-12-03T13:42:22Z

## ⛔ Hard flags

- Single wallet holds 57.0% of supply (>= 50%): one actor can end this market at will.

## On-chain verification (Solana RPC)

Unavailable for this token: skipped in fixture mode — offline synthetic data makes no network reads. The score above does not depend on this layer.

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 0.0 / 25 | top-10 holders control 87.7% of supply; largest wallet 57.0% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 0.0 / 20 | pool reserve $3,100 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 0.0 / 10 | reserve is 0.22% of FDV ($1,400,000) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 0.0 / 15 | 24h volume $210,000 = 67.74x the reserve; extreme churn relative to depth: consistent with manufactured volume | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 5.2 / 10 | pool age 37.9 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 3.1 / 10 | 290 buys vs 640 sells (31% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 0.0 / 10 | price is 82.0% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| fdv_usd | `fixture:tokens/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| holder_count_sampled | `fixture:holders/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| market_cap_usd | `fixture:tokens/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| max_drawdown_24h_pct | `fixture:ohlcv/RugLetPool11111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| pool_created_at | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| price_usd | `fixture:tokens/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| reserve_usd | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| sells_h24 | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| top10_pct | `fixture:holders/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| top1_pct | `fixture:holders/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| total_supply | `fixture:tokens/RugLetToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| volume_h24_usd | `fixture:new_pools.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
