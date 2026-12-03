# 🟢 SolPup (SOLPUP) — PROMISING

> ⚠️ **OFFLINE FIXTURE MODE — this report was generated from synthetic test data in the repo's fixtures/ folder. It is NOT live market data.**

- **Total score:** 100.0 / 100
- **Verdict:** PROMISING
- **Why this verdict:** Score 100.0/100 clears the 70-point PROMISING bar with no hard flags.
- **Scan source:** Established Solana pools (megafilter screen) (fixture data)
- **Token (Solana):** `SoLPupToken1111111111111111111111111111111`
- **Pool (Solana):** `SoLPupPool11111111111111111111111111111111`
- **Report generated:** 2026-12-03T13:42:22Z

## Cross-checks

- Selection: this pool passed the established-pool screen on the CoinGecko megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h volume >= $10k, pool age >= 24h. The screen selects which pools get audited; it awards no score points.

## On-chain verification (Solana RPC)

Unavailable for this token: skipped in fixture mode — offline synthetic data makes no network reads. The score above does not depend on this layer.

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 25.0 / 25 | top-10 holders control 22.4% of supply; largest wallet 6.2% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 20.0 / 20 | pool reserve $310,000 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 10.0 / 10 | reserve is 14.76% of FDV ($2,100,000) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $620,000 = 2.00x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 10.0 / 10 | pool age 123.5 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 620 buys vs 450 sells (58% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 10.0 / 10 | price is 12.0% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `fixture:megafilter.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| fdv_usd | `fixture:tokens/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| holder_count_sampled | `fixture:holders/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| market_cap_usd | `fixture:tokens/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| max_drawdown_24h_pct | `fixture:ohlcv/SoLPupPool11111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| pool_created_at | `fixture:megafilter.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| price_usd | `fixture:tokens/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| reserve_usd | `fixture:megafilter.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| sells_h24 | `fixture:megafilter.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| top10_pct | `fixture:holders/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| top1_pct | `fixture:holders/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| total_supply | `fixture:tokens/SoLPupToken1111111111111111111111111111111.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |
| volume_h24_usd | `fixture:megafilter.json (synthetic offline test data)` | 2026-12-03T13:42:22Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
