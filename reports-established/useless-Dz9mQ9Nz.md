# 🟢 USELESS COIN (USELESS) — PROMISING

- **Total score:** 84.7 / 100
- **Verdict:** PROMISING
- **Why this verdict:** Score 84.7/100 clears the 70-point PROMISING bar with no hard flags.
- **Scan source:** Established Solana pools (megafilter screen) (live data)
- **Token (Solana):** `Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk`
- **Pool (Solana):** `Q2sPHPdUWFMg7M7wwrQKLrn619cAucfRsmhVJffodSp`
- **Report generated:** 2026-12-03T14:11:08Z

## Cross-checks

- Selection: this pool passed the established-pool screen on the CoinGecko megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h volume >= $10k, pool age >= 24h. The screen selects which pools get audited; it awards no score points.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** revoked (none)
- **Freeze authority:** revoked (none)
- **Decimals:** 6
- **Total supply (on-chain):** 999,076,963.82 USELESS
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999543 · read at 2026-12-03T14:10:46Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 17.7 / 25 | top-10 holders control 38.2% of supply; largest wallet 8.5% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 20.0 / 20 | pool reserve $2,541,943 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 2.0 / 10 | reserve is 2.78% of FDV ($91,365,294) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $2,468,608 = 0.97x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 10.0 / 10 | pool age 5198.1 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 6231 buys vs 6905 sells (47% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 10.0 / 10 | price is 9.6% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:42Z |
| fdv_usd | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk` | 2026-12-03T14:10:42Z |
| holder_count_sampled | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk/top_holders` | 2026-12-03T14:10:42Z |
| market_cap_usd | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk` | 2026-12-03T14:10:42Z |
| max_drawdown_24h_pct | `/onchain/networks/solana/pools/Q2sPHPdUWFMg7M7wwrQKLrn619cAucfRsmhVJffodSp/ohlcv/hour?aggregate=1&limit=24` | 2026-12-03T14:10:42Z |
| pool_created_at | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:42Z |
| price_usd | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk` | 2026-12-03T14:10:42Z |
| reserve_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:42Z |
| sells_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:42Z |
| top10_pct | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk/top_holders` | 2026-12-03T14:10:42Z |
| top1_pct | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk/top_holders` | 2026-12-03T14:10:42Z |
| total_supply | `/onchain/networks/solana/tokens/Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk` | 2026-12-03T14:10:42Z |
| volume_h24_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:42Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
