# 🟢 FLOAT (FLOAT) — PROMISING

- **Total score:** 93.9 / 100
- **Verdict:** PROMISING
- **Why this verdict:** Score 93.9/100 clears the 70-point PROMISING bar with no hard flags.
- **Scan source:** Established Solana pools (megafilter screen) (live data)
- **Token (Solana):** `Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr`
- **Pool (Solana):** `FJk9sajdc2Q4heRPPu3yLzkmf2ZByZkpiHQLv9e2bn5A`
- **Report generated:** 2026-12-03T14:11:08Z

## Cross-checks

- Selection: this pool passed the established-pool screen on the CoinGecko megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h volume >= $10k, pool age >= 24h. The screen selects which pools get audited; it awards no score points.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** revoked (none)
- **Freeze authority:** revoked (none)
- **Decimals:** 6
- **Total supply (on-chain):** 825,427,160.1 FLOAT
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999641 · read at 2026-12-03T14:11:08Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 21.9 / 25 | top-10 holders control 30.5% of supply; largest wallet 8.6% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 16.9 / 20 | pool reserve $212,248 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 10.0 / 10 | reserve is 16.59% of FDV ($1,279,559) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $208,414 = 0.98x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 10.0 / 10 | pool age 855.9 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 983 buys vs 588 sells (63% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 10.0 / 10 | price is 1.4% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:11:04Z |
| fdv_usd | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr` | 2026-12-03T14:11:04Z |
| holder_count_sampled | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr/top_holders` | 2026-12-03T14:11:04Z |
| market_cap_usd | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr` | 2026-12-03T14:11:04Z |
| max_drawdown_24h_pct | `/onchain/networks/solana/pools/FJk9sajdc2Q4heRPPu3yLzkmf2ZByZkpiHQLv9e2bn5A/ohlcv/hour?aggregate=1&limit=24` | 2026-12-03T14:11:04Z |
| pool_created_at | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:11:04Z |
| price_usd | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr` | 2026-12-03T14:11:04Z |
| reserve_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:11:04Z |
| sells_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:11:04Z |
| top10_pct | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr/top_holders` | 2026-12-03T14:11:04Z |
| top1_pct | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr/top_holders` | 2026-12-03T14:11:04Z |
| total_supply | `/onchain/networks/solana/tokens/Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr` | 2026-12-03T14:11:04Z |
| volume_h24_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:11:04Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
