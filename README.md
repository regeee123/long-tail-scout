# 🔍 Long Tail Scout

**An autonomous due-diligence agent for Solana tokens — brand-new launches
and established pools alike.**

*The deterministic one: a published rule set, hard flags, direct on-chain
verification, and a receipt for every number. No LLM guesses, no black box —
if a verdict can't be re-derived by hand from the evidence in its own
report, it doesn't ship.*

**Live demo:** [regeee123.github.io/long-tail-scout](https://regeee123.github.io/long-tail-scout/) — a real established-pool scan; every token in the table links to its full report.

**Use it without installing anything:** the Scout also runs as a Telegram bot — open the bot, paste any Solana token address, and the verdict comes back as a chat message (see [Telegram bot](#telegram-bot)).

Dozens of new Solana pools open every hour, and most new tokens are dead,
illiquid, or controlled by a handful of wallets within days. Checking one by
hand means opening five tabs and reading holder lists, pool reserves and
trade flow one token at a time — by the time you finish, the market has moved.
And "established" is no guarantee either: fame and liquidity can hide a
supply map controlled by a single wallet (see the TRUMP report below).

Long Tail Scout does that work on its own. It scans Solana pools through the
**CoinGecko Onchain API**, assembles a full data picture per token (pool,
token info, top holders, hourly OHLCV, megafilter cross-check), scores it
with a **transparent, published rule set**, and writes a due-diligence report
in which **every number is traceable to the API response it came from** —
endpoint and fetch timestamp included. No invented figures, no black box:
a verdict you can re-derive by hand.

Built for the **Long Tail: a CoinGecko API Hackathon on Solana** (AI Agents
track). The entire project was written from scratch during the hackathon
(1–15 Dec 2026).

## What it produces

For every scan:

- `index.html` — a scan dashboard: every token, its score, verdict, top signal.
- One report per token (`.html` + `.md`): total score, verdict
  (**PROMISING / WATCH / AVOID**), a plain-language "why this verdict" line,
  hard flags, an at-a-glance metric strip, a per-rule scoring breakdown
  (points, observed value, reasoning, data source), and a full provenance
  table.
- `watchlist.md` — the same results as a compact Markdown digest.

Every report names the scan source that produced it, and a report folder
always holds exactly one scan — never a mix of runs.

Sample output (offline fixture runs, synthetic data):
[`docs/sample-output/index.html`](docs/sample-output/index.html) (newest pools) ·
[`docs/sample-output-established/index.html`](docs/sample-output-established/index.html) (established screen) ·
Real live output committed in this repo:
[`reports-established/`](reports-established/) (established screen — the
run tabulated below) and [`reports/`](reports/) (newest pools — the latest
run behind the newest-pools summary below; `reports/` is also the folder
your own scans write to by default).

## Screenshots (live data, 3 Dec 2026)

**Established-pool scan — the dashboard.** Seven PROMISING, two WATCH, one
AVOID: the full verdict range on real pools.

![Established scan dashboard](docs/screenshots/index-established.png)

**A PROMISING report (CATE, 96.5/100)** — distributed holders, deep reserve,
calm price path, and the receipts for every number.

![CATE due-diligence report](docs/screenshots/report-cate-promising.png)

**The same rules, applied to a famous token (OFFICIAL TRUMP).** $3.74M
reserve, $3.58M daily volume, 684-day-old pool — and still AVOID, because
one wallet holds 70.6% of the supply and a hard flag overrides its 65.0
points. Liquidity is not the same as safety.

![TRUMP hard-flag report](docs/screenshots/report-trump-hard-flag.png)

**Newest-pools scan** — minutes-old launches, scored by the identical rules:

![Newest pools scan dashboard](docs/screenshots/index-new-pools.png)

## Live results (real CoinGecko data, not fixtures)

Two scan sources, **one scoring rule set**. The source selects *which*
pools get audited; it never changes how they are scored.

**Established screen** — live scan, 3 Dec 2026 (pools passing the screen in
[Two scan sources](#two-scan-sources-one-rule-set)):

| Token | Score | Verdict | Binding signal |
|---|---|---|---|
| Catecoin (CATE) | 96.5 | 🟢 PROMISING | reserve 6.9% of FDV |
| FLOAT (FLOAT) | 93.9 | 🟢 PROMISING | reserve 16.6% of FDV |
| Super Inu (SI) | 87.7 | 🟢 PROMISING | reserve 3.1% of FDV |
| Claudia (CLAUDIA) | 86.2 | 🟢 PROMISING | reserve 4.8% of FDV |
| USELESS COIN (USELESS) | 84.7 | 🟢 PROMISING | reserve 2.8% of FDV |
| DogWifJob (JOB) | 81.7 | 🟢 PROMISING | reserve 5.0% of FDV |
| STONK (STONK) | 72.1 | 🟢 PROMISING | volume 19× reserve — churn risk noted |
| Quantus (QTC) | 66.9 | 🟡 WATCH | top-10 holders control 69.0% |
| OFFICIAL TRUMP (TRUMP) | 65.0 | 🔴 AVOID | **hard flag:** one wallet holds 70.6% |
| Quantum Inu (QI) | 64.7 | 🟡 WATCH | volume 26× reserve — churn risk noted |

**Newest pools** — ten live scans on 2–3 Dec 2026 audited **100 brand-new
tokens: 100 AVOID** (the committed newest-pools scan scores 0.0–35.0). That
is not a malfunction; it is an
accurate picture of the riskiest slice of the market (minutes-old pump.fun
launches with concentrated supply and thin reserves), and it is why the
established screen exists as a second source: a due-diligence tool should
be able to show what "good" looks like, not only reject the worst.

## Quick start (under 5 minutes, no API key needed)

Requires Python 3.11+. **No third-party packages** — the standard library is
all it uses, so there is nothing to install.

```bash
git clone <this-repo>
cd long-tail-scout        # the cloned folder (repo name)

# 1) Offline demo on synthetic fixture data (no key, no network):
python3 scout.py scan --mode fixture

# 2) Read the results:
#    reports/index.html  (dashboard)  + one report per token
```

> New to the Scout? The [step-by-step tutorial](docs/TUTORIAL.md) walks through every command, teaches you to read a report (with the TRUMP hard-flag case as the worked example), and covers watch mode, MCP, the Telegram bot, and troubleshooting.

### Live mode

```bash
cp .env.example .env     # then paste your CoinGecko API key into .env
python3 scout.py scan --mode live        # one scan of the newest pools
python3 scout.py scan --mode live --source established   # one established-screen scan
python3 scout.py watch --mode live       # autonomous loop (default: every 15 min)
python3 scout.py check <mint-or-pool-address> --mode live   # full report for ONE token
```

Live mode refuses to start without `COINGECKO_API_KEY` and tells you exactly
what to do. **Never commit a real key** — `.env` is git-ignored.

Useful flags: `--source new|established` (pool population), `--report-dir DIR`,
`--limit N` (pools per scan), `--interval SECONDS` (watch mode). Configuration
via environment is documented in [`.env.example`](.env.example).

## How CoinGecko API is used

CoinGecko data is the product's raw material — five Onchain API surfaces are
composed into one due-diligence workflow (all through a single adapter module,
`src/long_tail_scout/coingecko.py`):

| Endpoint | What the agent takes from it |
|---|---|
| `GET /onchain/networks/solana/new_pools` | Discovery: the newest Solana pools, with reserve, 24h volume, buy/sell counts, creation time |
| `GET /onchain/networks/solana/tokens/{address}` | Token info: price, FDV, market cap, total supply |
| `GET /onchain/networks/solana/tokens/{address}/top_holders` | Holder concentration: top-1 and top-10 supply share |
| `GET /onchain/networks/solana/pools/{pool}/ohlcv/hour` | Price path: 24h drawdown from peak (is demand/liquidity leaving?) |
| `GET /onchain/pools/megafilter` | Two roles: (1) cross-check for new pools — does the pool also surface in the Analyst-plan megafilter set? Noted on the report when it does. (2) Discovery for the established screen — the pool set the screen selects from |

Every figure in a report carries its provenance — the endpoint above plus the
UTC fetch timestamp — in a "Data provenance" table. Data is attributed to
CoinGecko wherever it is shown (see the footer of any report).

## How Solana is used

Solana is the agent's entire field of work:

- All discovery and measurement is **Solana onchain data** served by the
  CoinGecko Onchain API: Solana pools, Solana token mints, Solana holder
  wallets and Solana DEX trading flow (Raydium and the wider Solana DEX set
  the API indexes).
- Reports identify every subject by its Solana mint address and pool address,
  so any reader can verify the same token on a Solana explorer.
- The scoring methodology is built for Solana's launch dynamics specifically:
  extremely fast pool creation, thin early liquidity, and concentrated
  insider supply are the normal failure modes of new Solana tokens.
- **Direct on-chain verification (Solana JSON-RPC).** The Scout does not
  take CoinGecko's word for the facts that matter most — it also reads the
  blockchain itself. For every scanned mint it queries the public Solana
  JSON-RPC (`getAccountInfo` + `getTokenLargestAccounts`, endpoint
  configurable via `SOLANA_RPC_URL`): **mint authority** present or revoked,
  **freeze authority** present or revoked, **decimals and total supply**,
  and the **largest accounts' share of supply**, cross-checked against
  CoinGecko's top-holder picture. Results appear in each report as an
  "On-chain verification (Solana RPC)" section with their own provenance
  (RPC endpoint, chain slot, read timestamp) and in the scan index as a
  badge. These are **reported signals, not score inputs** — the scoring
  engine never reads them; they are printed next to the verdict so a human
  (or another agent) sees the chain's own testimony beside the score.
  A failed or rate-limited read is disclosed as "unavailable", never
  estimated.

## Use as an MCP tool

The Scout is built for the AI Agents track in both directions: it is an
agent, and it is a tool other agents can hire. `scout.py mcp` runs a
minimal [MCP](https://modelcontextprotocol.io) server over stdio
(JSON-RPC 2.0, standard library only — `initialize`, `tools/list`,
`tools/call`):

```bash
COINGECKO_API_KEY=... python3 scout.py mcp --mode live    # or --mode fixture, offline
```

| Tool | What it returns |
|---|---|
| `scan_new_pools` | Structured results for the newest Solana pools (optional `limit`) |
| `scan_established` | Structured results for the established screen (optional `limit`) |
| `check_token` | One mint (or pool) address → the full scored report as structured JSON: score, verdict, per-rule breakdown, metric provenance, on-chain verification, plus the rendered Markdown report |

The CLI twin of `check_token` is `python3 scout.py check <address>` — both
run the same shared pipeline (`agent.check_candidate`), so the surfaces
cannot drift. A self-test that spawns the server and calls `check_token`
lives in `tests/test_mcp.py`.

## Telegram bot

The third surface is the one with no install at all: `scout.py bot`
runs a long-polling Telegram bot, so anyone who can open Telegram can
use the Scout — no clone, no terminal, no Python.

- Paste any Solana token mint (or pool) address → the bot runs the
  same `check` pipeline and replies with the verdict as a chat
  message: score, a plain-language bottom line (📌 Intinya) naming
  the strongest and weakest rules — with an explicit caution when a
  PROMISING verdict hides a near-zero rule — hard flags verbatim, the
  on-chain verification line, and a per-rule points list (one rule
  per line; sections separated by blank lines, header and labels
  bold, token names HTML-escaped).
  Chat replies are in Indonesian; the engine's rule observations are
  quoted as written.
- `/scan` → a fresh newest-pools scan, answered with the same brief
  watch mode posts.
- `/start` and `/help` explain the bot in plain language, with a
  worked example address to try.

```bash
SCOUT_TELEGRAM_BOT_TOKEN=... python3 scout.py bot --mode live
```

Operator notes: the token comes from [@BotFather](https://t.me/BotFather)
and is read from the environment only (never logged — failure reasons
are redacted before logging, exactly as in `notify.py`). Long polling
needs no webhook, public port, or domain. Requests are served one at a
time with a per-chat cooldown (10 s), and
`SCOUT_TELEGRAM_ALLOWED_CHATS` can restrict the bot to listed chat
ids — left unset, the bot is open to anyone who finds it, and every
check spends the operator's CoinGecko quota (see `.env.example`).
`--mode fixture` runs the identical bot logic offline against the
fixture data — that is the tested demo path. See
`src/long_tail_scout/bot.py`.

## Two scan sources, one rule set

`--source` chooses the population a scan audits:

- **`new`** (default) — the newest Solana pools from the new-pools endpoint:
  minutes-old launches, the riskiest slice of the market. This is the
  early-warning use case: catch concentrated, illiquid launches before
  anyone puts money in.
- **`established`** — pools selected from the CoinGecko **megafilter**
  surface that pass a published screen: **reserve ≥ $100k, 24h volume
  ≥ $10k, pool age ≥ 24h**. The screen is *selection only* — it decides
  which pools get audited and awards no score points. Survivors face
  exactly the same seven rules and hard flags as a minutes-old launch,
  which is how a $3.74M-reserve famous token can still land on AVOID.

## Scoring methodology (published, reproducible)

Total 100 points across seven rules; thresholds are constants in
`src/long_tail_scout/scoring.py`:

| Rule | Max | Full points when | Zero when |
|---|---|---|---|
| Holder concentration (top-10 share) | 25 | ≤ 25% | ≥ 70% |
| Liquidity depth (pool reserve) | 20 | ≥ $250k | ≤ $5k |
| Liquidity vs valuation (reserve / FDV) | 10 | ≥ 10% | ≤ 1% |
| Volume / liquidity turnover (24h) | 15 | 0.1×–5× band | zero 24h volume scores 0; > 15× churn also 0 (near-zero but nonzero volume scores 2/15) |
| Pool age | 10 | ≥ 72 h | ≤ 1 h |
| Buy/sell balance (24h) | 10 | 45–65% buys | one-sided extremes |
| Price stability (24h drawdown from peak) | 10 | ≤ 20% | ≥ 70% |

**Verdicts:** ≥ 70 PROMISING · 45–69 WATCH · < 45 AVOID.
**Hard flags cap the verdict at AVOID regardless of points:** a single wallet
holding ≥ 50% of supply, or a pool reserve under $2,000 (no realistic exit).
**Missing data scores 0 for that rule and is disclosed in the report** — the
agent never estimates a number it did not receive.

## Reliability (an agent that runs on its own)

- **Rate-limit aware:** token-bucket limiter at 400 requests/minute by default
  (Analyst plan ceiling: 500 RPM), configurable via `SCOUT_RATE_LIMIT_RPM`.
- **Retries:** exponential backoff with jitter on 429/5xx/network errors,
  honouring `Retry-After`.
- **Caching:** in-memory TTL cache so repeat scans don't re-fetch fresh data.
- **Failure isolation:** one malformed token or failed endpoint never kills a
  scan; the failure is logged and the scan completes for the rest.
- **Observable:** structured JSON-lines logging for every scan, request and
  failure; clean shutdown on SIGINT/SIGTERM.
- **Telegram briefs (optional, watch mode):** when a cycle finds something
  worth a human's attention — a PROMISING or WATCH verdict, or a hard-flag
  catch — the agent posts one compact brief (verdicts, scores, top signals,
  flag reasons, scan split) to a Telegram chat via a bot. Set
  `SCOUT_TELEGRAM_BOT_TOKEN` + `SCOUT_TELEGRAM_CHAT_ID` (see `.env.example`),
  or pass `--notify` to `watch` to request it explicitly and be warned if it
  is not configured. Delivery is best-effort and failure-isolated: a failed
  send is logged (the bot token is never logged) and never disturbs the loop.

## Architecture

```
scout.py                  zero-install entry point
src/long_tail_scout/
  cli.py                  scan / watch / check / mcp / bot commands
  agent.py                scan orchestration, single-token check, autonomous loop
  coingecko.py            the ONLY module that talks to CoinGecko (live + fixture backends)
  solana_rpc.py           direct Solana JSON-RPC reads (mint authorities, supply, largest accounts)
  mcp_server.py           MCP server over stdio: scan_new_pools / scan_established / check_token
  notify.py               Telegram brief delivery for watch mode (Bot API, env-configured, failure-isolated)
  bot.py                  Telegram bot surface: long-polling chat front-end (paste an address, get the verdict)
  http_client.py          rate limiter, retry/backoff, TTL cache
  scoring.py              the published rule set (pure functions)
  report.py               Markdown + HTML reports, provenance, attribution
  models.py               Metric = value + endpoint + fetch timestamp
  config.py               environment-only configuration (key never on disk in code)
  errors.py               typed error hierarchy (ScoutError + API/fixture/RPC errors)
  logging_util.py         structured JSON-lines logging (one JSON object per line)
fixtures/                 synthetic API-shaped test data (NOT live data — see fixtures/README.md)
tests/                    unit + end-to-end tests (stdlib unittest)
docs/sample-output/       a committed fixture-mode run, readable without running anything
```

## Tests

```bash
python3 -m unittest discover -s tests
```

132 tests: scoring rules and verdict caps, fixture adapter assembly and
provenance, the established screen (selection, provenance, CLI end-to-end),
report grounding/attribution, report-folder snapshot hygiene, HTTP
retry/cache/rate-limit behaviour, the check command, the MCP server,
Solana RPC verification (parsing, authority labels, holder cross-check,
failure isolation, rate-limit circuit breaker, on-chain report rendering),
round-2 audit regressions (missing-data disclosure naming, NaN/negative
input sanitization at the scoring, assembly and JSON-parse boundaries,
zero-volume turnover, fixture-mode reproducibility byte-for-byte against
the committed sample output), round-3 audit regressions (MCP frame
hardening — one malformed frame can never kill the server, limit/interval
validation, clean exit-2 output-path errors, RPC cross-check plausibility
bounds, I/O-free signal handling, explicit empty-address rejection),
Telegram brief delivery (composition from real scan results, the
nothing-worth-sending gate, env config gating, bounded-retry failure
isolation, bot-token redaction from logs), the Telegram bot (update
parsing and address detection, /start + /help, check replies traced to
the fixture result and to the committed TRUMP sample, the PROMISING-
with-a-zero-rule caution regression, hostile-name HTML escaping, /scan briefs,
per-chat cooldown, allowlist accept/reject, malformed-update
isolation, bot-token redaction, clean shutdown), and
an end-to-end CLI smoke test (fixture scan + the live-mode missing-key
error).

## Development notes

- **Stack choice:** Python 3.11+ (developed on 3.12), standard library only. A judge can run this
  repo from the README with zero installation steps and zero dependency risk;
  the workload (scheduled HTTP polling, JSON normalisation, report rendering)
  needs nothing beyond `urllib`, `json` and `html`.
- Fixture mode exists so the full pipeline — discovery, scoring, reporting —
  is testable and demoable offline. Fixture data is synthetic and labelled as
  such everywhere it appears; it is never presented as live market data.

## License

MIT — see [LICENSE](LICENSE).

---

Data provided by [CoinGecko API](https://www.coingecko.com/en/api). Reports
are automated research, not financial advice.
