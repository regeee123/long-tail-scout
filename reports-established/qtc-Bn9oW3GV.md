# 🟡 Quantus (QTC) — WATCH

- **Total score:** 66.9 / 100
- **Verdict:** WATCH
- **Why this verdict:** Score 66.9/100 sits in the 45–69 WATCH band: no hard flags, but not enough strength for PROMISING.
- **Scan source:** Established Solana pools (megafilter screen) (live data)
- **Token (Solana):** `Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8`
- **Pool (Solana):** `EQp1nZgMJPkbvoYeCkrFpAUdhfzM65TvxtXdBc2BjGN5`
- **Report generated:** 2026-12-03T14:11:08Z

## Cross-checks

- Selection: this pool passed the established-pool screen on the CoinGecko megafilter surface (/onchain/pools/megafilter) — reserve >= $100k, 24h volume >= $10k, pool age >= 24h. The screen selects which pools get audited; it awards no score points.

## On-chain verification (Solana RPC)

*Read directly from the Solana blockchain via JSON-RPC, independent of CoinGecko. Reported signals only — these facts are NOT inputs to the score above.*

- **Mint authority:** ACTIVE — FvULawNPGBbuwYus74ECaQoV1oH9Tk6XPN7VPN51NYds
- **Freeze authority:** revoked (none)
- **Decimals:** 9
- **Total supply (on-chain):** 39,787.07 QTC
- **Holder cross-check:** On-chain largest-accounts read unavailable, so no holder cross-check was possible.
- **Partial read:** largest-accounts read skipped: the RPC endpoint rate-limited this call earlier in this run (a dedicated SOLANA_RPC_URL removes the limit)
- **Provenance:** Solana JSON-RPC `https://api.mainnet-beta.solana.com` · slot 476999558 · read at 2026-12-03T14:10:49Z

## Scoring breakdown

| Rule | Points | Observed | Why |
|---|---|---|---|
| Holder concentration | 0.6 / 25 | top-10 holders control 69.0% of supply; largest wallet 47.7% | Concentrated supply can be dumped or used to fake every other metric. Full points at <=25% held by the top 10, zero at >=70%. |
| Liquidity depth | 20.0 / 20 | pool reserve $1,841,258 | Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — below that, ordinary sell orders move the price violently. |
| Liquidity vs valuation | 10.0 / 10 | reserve is 68.50% of FDV ($2,688,023) | A token valued far above its pool depth has a paper valuation: the exit is a fraction of the headline number. Full points at >=10%, zero at <=1%. |
| Volume / liquidity turnover | 15.0 / 15 | 24h volume $6,630,349 = 3.60x the reserve; inside the healthy discovery band (0.1x-5x) | Turnover compares trading activity with the depth that must absorb it. Both silence and frenzy are penalised; organic discovery sits between. |
| Pool age | 10.0 / 10 | pool age 502.7 hours | Time is the cheapest audit: most failed launches die within hours. Full points at >=72h, near zero inside the first hour. |
| Buy/sell balance (24h) | 10.0 / 10 | 37082 buys vs 31904 sells (54% buys) | Balanced flow (45-65% buys) scores full points. Sell-dominated flow signals distribution; one-sided buy frenzies signal promotion, not demand. |
| Price stability (24h OHLCV) | 1.3 / 10 | price is 63.4% below its 24h peak | A large fall from the peak means demand or liquidity is already leaving. Full points at <=20% drawdown, zero at >=70%. |

## Data provenance

| Metric | Source endpoint | Fetched at (UTC) |
|---|---|---|
| buys_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:46Z |
| fdv_usd | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8` | 2026-12-03T14:10:46Z |
| holder_count_sampled | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8/top_holders` | 2026-12-03T14:10:46Z |
| market_cap_usd | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8` | 2026-12-03T14:10:46Z |
| max_drawdown_24h_pct | `/onchain/networks/solana/pools/EQp1nZgMJPkbvoYeCkrFpAUdhfzM65TvxtXdBc2BjGN5/ohlcv/hour?aggregate=1&limit=24` | 2026-12-03T14:10:46Z |
| pool_created_at | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:46Z |
| price_usd | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8` | 2026-12-03T14:10:46Z |
| reserve_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:46Z |
| sells_h24 | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:46Z |
| top10_pct | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8/top_holders` | 2026-12-03T14:10:46Z |
| top1_pct | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8/top_holders` | 2026-12-03T14:10:46Z |
| total_supply | `/onchain/networks/solana/tokens/Bn9oW3GVKQdgNJG5w5P53dbuZfUtAehwFAniZYry68T8` | 2026-12-03T14:10:46Z |
| volume_h24_usd | `/onchain/pools/megafilter?page=1&networks=solana` | 2026-12-03T14:10:46Z |

---
Data provided by [CoinGecko API](https://www.coingecko.com/en/api). This report is automated research, not financial advice.
