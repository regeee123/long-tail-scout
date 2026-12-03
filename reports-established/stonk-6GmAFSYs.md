# 🟢 STONK (STONK) — PROMISING

- **Total score:** 72.1 / 100
- **Verdict:** PROMISING
- **Why this verdict:** Score 72.1/100 clears the 70-point PROMISING bar with no hard flags.
- **Scan source:** Established Solana pools (megafilter screen) (live data)
- **Token (Solana):** `6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx`
- **Pool (Solana):** `zxTpi4BtaWX3mgdAPoezkMD1hxx8CdeCfrqXMWvSCLX`
- **Report generated:** 2026-12-03T14:11:08Z

## Cross-checks

- Selection: this pool passed the established-pool screen on the CoinGecko megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h volume >= $10k, pool age >= 24h. The screen selects which pools get audited; it awards no score points.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** revoked (none)
- **Freeze authority:** revoked (none)
- **Decimals:** 9
- **Total supply (on-chain):** 762,825,943.91 STONK
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999513 · read at 2026-12-03T14:10:39Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 25.0 / 25 | top-10 holders control 20.7% of supply; largest wallet 5.8% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 20.0 / 20 | pool reserve $560,032 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 0.2 / 10 | reserve is 1.22% of FDV ($45,975,547) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 0.0 / 15 | 24h volume $10,782,546 = 19.25x the reserve; extreme churn relative to depth: consistent with manufactured volume | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 10.0 / 10 | pool age 2715.3 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 57840 buys vs 58068 sells (50% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 6.9 / 10 | price is 35.6% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:35Z |
| fdv_usd | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx` | 2026-12-03T14:10:35Z |
| holder_count_sampled | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx/top_holders` | 2026-12-03T14:10:35Z |
| market_cap_usd | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx` | 2026-12-03T14:10:35Z |
| max_drawdown_24h_pct | `/onchain/networks/solana/pools/zxTpi4BtaWX3mgdAPoezkMD1hxx8CdeCfrqXMWvSCLX/ohlcv/hour?aggregate=1&limit=24` | 2026-12-03T14:10:35Z |
| pool_created_at | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:35Z |
| price_usd | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx` | 2026-12-03T14:10:35Z |
| reserve_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:35Z |
| sells_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:35Z |
| top10_pct | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx/top_holders` | 2026-12-03T14:10:35Z |
| top1_pct | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx/top_holders` | 2026-12-03T14:10:35Z |
| total_supply | `/onchain/networks/solana/tokens/6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx` | 2026-12-03T14:10:35Z |
| volume_h24_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:35Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
