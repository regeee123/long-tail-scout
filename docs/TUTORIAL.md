# Tutorial — Using Long Tail Scout

A hands-on guide to running the Scout, reading its reports, and wiring it
into other agents. Every command below was executed against this code and
every quoted output is real. For the design rationale and methodology, see
the [README](../README.md); this document is the operating manual.

---

## 1. What Scout is, and who it's for

Long Tail Scout is an autonomous due-diligence agent for Solana tokens. It
pulls pool, holder, and price-path data from the CoinGecko Onchain API,
scores each token against a published 100-point rule set with two hard
flags, and writes a report in which every number names the endpoint it
came from.

It is for Solana traders and researchers who screen new launches (or
re-check established pools) and want a fast, evidence-backed first pass —
and for agent builders who want that screening as a callable tool (§8) —
or as a Telegram bot anyone can simply talk to (§9).

## 2. Install

Requirements: **Python 3.11+** and nothing else. The Scout uses only the
standard library — there is no `pip install` step and no dependency risk.

```bash
git clone <this-repo>
cd long-tail-scout        # the cloned folder (repo name)
```

Fixture mode (next section) needs no configuration at all. For live mode,
create your local config once:

```bash
cp .env.example .env      # then paste your CoinGecko API key into .env
```

`.env` is git-ignored; never commit a real key. Every setting in that file
is explained in §10.

## 3. Quickstart — your first scan (offline, 1 minute)

Fixture mode runs the full pipeline — discovery, scoring, reporting — on
synthetic data bundled in `fixtures/`. No API key, no network.

```bash
python3 scout.py scan --mode fixture
```

The Scout prints structured JSON log lines while it works (one per event;
see §11), then a human summary. The real terminal output ends with:

```
PROMISING 100.0  SOLPUP     -> reports/solpup-SoLPupTo.html
WATCH      55.7  MOONCAT    -> reports/mooncat-MoonCatT.html
AVOID       8.3  RUGLET     -> reports/ruglet-RugLetTo.html
Index: reports/index.html
```

**What you get** in `reports/` (use `--report-dir DIR` to write elsewhere):

| File | Contents |
|---|---|
| `index.html` | Scan dashboard: every token, score, verdict, top signal |
| `<token>-<mint>.html` / `.md` | The full per-token due-diligence report (§6) |
| `watchlist.md` | The same results as a compact Markdown digest |

A report folder always holds exactly one scan — the next scan replaces it.

**Meet the three fixture tokens.** They are synthetic, designed so each
verdict appears once:

- **SOLPUP — 100.0, PROMISING.** Healthy on every axis: top-10 holders
  control only 22.4% of supply, $310k reserve, balanced buy/sell flow,
  shallow drawdown. This is what "passes the screen" looks like.
- **MOONCAT — 55.7, WATCH.** No hard flag, but not strong: a thin $42k
  reserve and 49.5% top-10 concentration drag it into the middle band.
  WATCH means "not cleared, not condemned — look closer yourself."
- **RUGLET — 8.3, AVOID.** The hard-flag lesson: one wallet holds 57.0% of
  supply (≥ 50%), so the verdict is capped at AVOID. Its other numbers are
  also poor, so for the pure case of a flag overriding a *good* score, see
  the real TRUMP walkthrough in §6.

Every fixture report carries an "OFFLINE FIXTURE MODE" banner — synthetic
data is never dressed up as live data.

## 4. Live scans

Live mode needs `COINGECKO_API_KEY` set (via `.env` or the environment).
There are two scan sources; the scoring rules are identical for both —
`--source` only chooses *which pools get audited*.

```bash
# The newest Solana pools — minutes-old launches, the riskiest slice
python3 scout.py scan --mode live

# The established screen — older, deeper pools selected from the
# CoinGecko megafilter surface
python3 scout.py scan --mode live --source established
```

**The established screen** selects pools that pass three published floors:
reserve ≥ $100k, 24h volume ≥ $10k, pool age ≥ 24h. The screen is
selection only — it awards no score points. Survivors face exactly the
same seven rules and hard flags as a minutes-old launch, which is how a
famous, liquid token can still land on AVOID (§6).

**What to expect:**

- **Runtime:** roughly 30–60 seconds for the default 10 pools
  (`--limit N` changes the count). A single-token `check` (§5) takes
  ~30 seconds.
- **Output:** the same file set as fixture mode, in `reports/` unless you
  pass `--report-dir`. Reports are labelled "live data" and each metric
  carries the real endpoint and fetch timestamp.
- **Rate limits:** the client caps itself at 400 requests/minute
  (Analyst-plan ceiling is 500) and retries 429/5xx responses with
  exponential backoff, honouring `Retry-After`. A repeat scan reuses a
  short-lived in-memory cache instead of re-fetching fresh data.
- **Realistic results:** on the newest-pools source, expect most verdicts
  to be AVOID — that is an accurate picture of minutes-old launches, not a
  malfunction. The established screen produces the full verdict range.

## 5. Checking a single token: `check`

When you already have an address — from a chat tip, a scanner, a friend —
skip the scan and audit just that token:

```bash
# By token mint address (live)
python3 scout.py check 6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN --mode live

# The same token by its pool address — Scout resolves the pool to its token
python3 scout.py check 3C5YE97HADPDxZehYq9Cis8AXr9aNyrUsczKzE1nDbW9 --mode live
```

That mint is OFFICIAL TRUMP — the worked example of §6. The verified
terminal output of the first command:

```
AVOID      65.0  TRUMP      -> reports/trump-6p6xgHyF.html
  hard flag: Single wallet holds 70.6% of supply (>= 50%): one actor can end this market at will.
  on-chain (Solana RPC, reported only): mint revoked · freeze revoked
Report (Markdown): reports/trump-6p6xgHyF.md
Index: reports/index.html
```

`check` writes the same artefacts as a scan (per-token `.md` + `.html`,
plus an `index.html` and `watchlist.md` for the one token) and prints the
verdict, any hard flag, and a one-line on-chain summary to the terminal.
It works in fixture mode too — try it offline with the SOLPUP fixture mint
`SoLPupToken1111111111111111111111111111111`. An address the Scout cannot
resolve exits with code 2 and an explanatory error (see §11).

## 6. Reading a report

Open any per-token `.html` (rich layout) or `.md` (same content, plain
Markdown). Top to bottom:

### The verdict block

Name, total score out of 100, the verdict, and a **"Why this verdict"**
line in plain language. Verdict bands:

| Score | Verdict | Meaning |
|---|---|---|
| ≥ 70 | 🟢 PROMISING | Passed the screen — worth deeper research |
| 45–69 | 🟡 WATCH | Mixed evidence — not cleared, not condemned |
| < 45 | 🔴 AVOID | Failed the screen |
| any | 🔴 AVOID | …if a hard flag fired — flags override points |

### The at-a-glance strip (HTML)

Six headline metrics: pool reserve, top-10 holder share, 24h volume, 24h
drawdown, buys/sells, pool age. This is the 5-second version; everything
below it is the evidence.

### Hard flags

Shown directly under the verdict when they fire. Either flag caps the
verdict at AVOID no matter how many points the token earned:

1. **A single wallet holds ≥ 50% of supply** — one actor can end the
   market at will.
2. **Pool reserve < $2,000** — there is no realistic exit.

### Scoring breakdown

One row per rule: points earned / maximum, the **observed value**, a
plain-language "why this rule exists", and (in HTML) the source endpoint
for the inputs. The seven rules, in report order: holder concentration
(25), liquidity depth (20), liquidity vs valuation (10), volume/liquidity
turnover (15), pool age (10), buy/sell balance (10), price stability (10).
A rule whose data was unavailable scores 0 and says so — the Scout never
estimates a number it did not receive.

### Data provenance

Every metric, its source endpoint, and the UTC time it was fetched. This
table is the receipt: pick any number in the report and you can re-derive
the verdict by hand from the same API responses.

### On-chain verification (Solana RPC)

A separate section, read **directly from the Solana blockchain** via
JSON-RPC, independent of CoinGecko. It is printed beside the verdict as
reported signals — these facts are **not** inputs to the score.

- **Mint authority** — the key allowed to create *more* of this token.
  *Revoked (none)* means supply can never be inflated by the issuer.
  *Active* means more tokens can be minted at any time — a real risk the
  score does not capture.
- **Freeze authority** — the key allowed to freeze token accounts, i.e.
  stop specific wallets (including yours) from moving or selling the
  token. *Revoked* means nobody can do that. *Active* means the issuer
  retains that power.
- **Decimals / total supply (on-chain)** — the chain's own figures, to
  compare against the API's.
- **Holder cross-check** — the largest on-chain accounts' share of
  supply, compared with CoinGecko's top-holder picture. Two independent
  sources agreeing is stronger than either alone.
- **Provenance** — RPC endpoint, chain slot, read timestamp.

**The disclosed-unavailable case.** The free public Solana RPC throttles
the largest-accounts call hard. When that happens the section says so —
e.g. *"Holder cross-check: On-chain largest-accounts read unavailable…"*
plus a *"Partial read"* line explaining the rate limit — instead of
guessing. The authority and supply reads usually still succeed. A
dedicated RPC endpoint (`SOLANA_RPC_URL`, §10) removes the limit. In
fixture mode the whole section reads "skipped in fixture mode", because
offline synthetic data makes no network reads.

### Worked example: TRUMP, end to end

From the committed live sample (`reports-established/trump-6p6xgHyF.md`,
established screen, 3 Dec 2026):

- **The surface story sounds great.** Reserve **$3,735,105** (liquidity
  depth: full 20/20), 24h volume **$3,576,522** — 0.96× the reserve,
  inside the healthy band (turnover: 15/15), a pool **16,423 hours old**
  (~684 days; age: 10/10), balanced flow (4,801 buys vs 5,172 sells;
  10/10), price only 5.7% below its 24h peak (stability: 10/10).
- **Two rules already fail.** Reserve is just **0.45% of FDV**
  ($836,004,459), so liquidity-vs-valuation scores **0/10** — the exit is
  a fraction of the headline valuation. And the top-10 holders control
  **87.9%** of supply, so holder concentration scores **0/25**.
- **Points: 65.0.** That is inside the WATCH band — on points alone,
  TRUMP would be a "look closer".
- **The flag decides.** The provenance-backed holder data shows the
  **largest wallet holds 70.6%** of supply. The report's Hard flags
  section states it verbatim: *"Single wallet holds 70.6% of supply
  (>= 50%): one actor can end this market at will."* Verdict: **AVOID**,
  and the "Why this verdict" line says exactly that — *"Score 65.0/100,
  but capped at AVOID by 1 hard flag(s) — a hard flag overrides points."*
- **The chain agrees with the API's caution, separately.** The on-chain
  section shows mint and freeze authority both **revoked** (nobody can
  print more or freeze wallets — genuinely good), on-chain supply
  999,998,715.59 TRUMP, and the holder cross-check disclosed as
  unavailable because the public RPC throttled it. None of that changes
  the score; all of it is printed for your own judgement.

That is the whole method in one report: fame and liquidity earned real
points, concentration took them away, and a published hard flag — not a
vibe — made the final call. (Live figures drift slightly between runs
because the market moves; the committed sample is the fixed reference.)

## 7. Watch mode — the autonomous loop

```bash
python3 scout.py watch --mode live                    # every 15 minutes
python3 scout.py watch --mode live --interval 300     # every 5 minutes
python3 scout.py watch --mode live --source established
```

Watch runs a scan, waits, and repeats until you stop it (Ctrl-C /
SIGTERM — shutdown is clean). Each cycle **rewrites the report folder**
with the newest scan, so `reports/watchlist.md` is the file to bookmark
or sync if you want a rolling digest: verdict, token, score, top signal,
and a link to the full report, one row per token. The default interval
is 900 s (`SCOUT_INTERVAL_SECONDS`); `--interval` is in seconds. A failed
scan inside the loop is logged and the loop continues with the next cycle
rather than dying.

### Optional: Telegram briefs

Instead of only writing files, watch mode can deliver its findings to a
Telegram chat — the channel you already read. Setup:

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Open a chat with the bot (or add it to a group/channel) and get the
   target chat id (for a private chat, the `chat.id` shown by the Bot API
   `getUpdates` call after you message the bot works).
3. Set both variables (in `.env` or the environment):

```bash
SCOUT_TELEGRAM_BOT_TOKEN=<your bot token>
SCOUT_TELEGRAM_CHAT_ID=<your chat id>
```

4. Run watch. Having both variables set enables delivery on its own;
   `--notify` requests it explicitly and prints a warning at startup if
   the variables are missing:

```bash
python3 scout.py watch --mode live --notify
```

A brief is sent **only when a cycle found something worth sending** — at
least one PROMISING or WATCH verdict, or a hard-flag catch. A scan of
nothing but plain AVOIDs sends nothing. Delivery is best-effort: a failed
send is logged with its reason and the loop continues (one bounded retry
for transient failures; the bot token is never written to the logs).
Single `scan` runs never notify.

The brief for the offline fixture scan (synthetic data) looks like this:

```
🔍 Long Tail Scout — watch brief
Source: Newest Solana pools · 2026-12-03T13:42:22Z

🟢 PROMISING (1)
• SolPup (SOLPUP) — 100.0 · Holder concentration: top-10 holders control 22.4% of supply; largest wallet 6.2%

🟡 WATCH (1)
• MoonCat (MOONCAT) — 55.7 · Liquidity depth: pool reserve $42,000

⛔ Hard-flag catches (1)
• RugLet (RUGLET) — 8.3 AVOID
  ⚠ Single wallet holds 57.0% of supply (>= 50%): one actor can end this market at will.

Scanned 3 · 1 PROMISING · 1 WATCH · 1 AVOID
```

## 8. Using Scout as an MCP tool

Scout is also a tool other agents can hire. `scout.py mcp` runs a minimal
[MCP](https://modelcontextprotocol.io) server over **stdio** (JSON-RPC
2.0, standard library only). Start it the way any MCP host starts a local
server:

```bash
COINGECKO_API_KEY=... python3 scout.py mcp --mode live
# or, offline:  python3 scout.py mcp --mode fixture
```

Example configuration for a generic MCP client (Claude-style
`mcpServers` JSON):

```json
{
  "mcpServers": {
    "long-tail-scout": {
      "command": "python3",
      "args": ["scout.py", "mcp", "--mode", "live"],
      "cwd": "/path/to/long-tail-scout",
      "env": { "COINGECKO_API_KEY": "your-key-here" }
    }
  }
}
```

**The three tools:**

| Tool | Arguments | Returns |
|---|---|---|
| `scan_new_pools` | `limit` (optional, 1–50) | Structured results for the newest Solana pools |
| `scan_established` | `limit` (optional, 1–50) | Structured results for the established screen |
| `check_token` | `address` (required) | One mint (or pool) → the full scored report |

A `tools/call` request for `check_token`:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "check_token",
    "arguments": { "address": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN" }
  }
}
```

The response is a standard MCP tool result: `result.content[0].text`
holds the payload as a JSON string, and `result.structuredContent`
carries the same payload as an object. For `check_token` the payload
contains `token_address`, `pool_address`, `name`, `symbol`, `score`,
`verdict`, `hard_flags`, `rules` (the per-rule breakdown), `metrics`
(with provenance), `onchain_verification`, and `report_markdown` — the
full rendered Markdown report, so a calling agent can quote the same
receipt a human reads. Verified shape (fixture SOLPUP): `score: 100.0`,
`verdict: "PROMISING"`, `hard_flags: []`. Server logs go to **stderr**
in MCP mode, so stdout carries only protocol frames.

## 9. Use Scout in Telegram (no install)

Everything so far assumed a terminal. This surface doesn't: if someone
runs the Scout as a Telegram bot, using it is just a chat.

### As a user: three steps

1. Open the bot in Telegram (the operator gives you its @username) and
   send `/start`. The bot explains itself and suggests a first address
   to try.
2. Paste any Solana token mint (or pool) address — bare, or inside a
   sentence; the bot finds the address in your message.
3. Read the verdict that comes back: score, a plain-language bottom
   line, hard flags, the on-chain line, and the per-rule points as a
   short list, one rule per line, with blank lines between sections.
   Replies are in Indonesian (the bot's audience);
   the scoring engine's rule observations are quoted exactly as the
   engine writes them.

`/scan` runs a fresh newest-pools scan and answers with the same brief
watch mode posts (§7). Anything that isn't an address or a known
command gets a one-line pointer back to those two things. Requests are
served one at a time, with a short per-chat cooldown (10 s by
default) — a check spends real API calls, so the bot paces them.

### Worked example: TRUMP in chat

Paste the OFFICIAL TRUMP mint,
`6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN`, and — for the
committed sample's figures (§6; a live reply today may differ slightly
as the market moves) — the reply is:

```
🔴 OFFICIAL TRUMP (TRUMP) — AVOID
Score: 65.0 / 100

⛔ Hard flags:
• Single wallet holds 70.6% of supply (>= 50%): one actor can end this market at will.

⛓ On-chain (Solana RPC): mint revoked · freeze revoked

Rincian poin:
Holder 0/25
Likuiditas 20/20
Likuiditas vs valuasi 0/10
Aktivitas volume 15/15
Umur pool 10/10
Beli vs jual 10/10
Stabilitas harga 10/10

Data provided by CoinGecko API. Automated research, not financial advice.
```

(Shown as it renders in Telegram; the header and the section labels
arrive bold.) The same verdict, the same flag, the same receipts as
the full report — compressed to a chat message whose sections are
separated by blank lines. "Rincian poin" (points breakdown) is the
whole scoring breakdown as a vertical list, one rule per line, under
short plain labels. When a token carries hard flags, the flags are
the headline and nothing competes with them. Without flags, the
reply instead leads with 📌 Intinya — a one-line orientation naming
the strongest and the weakest rule with their points — followed by
the pair spelled out (💪 Kuat with label + points; ⚠️ Lemah with
label + points + the weakest rule's full observation, which appears
exactly once in the reply), and, whenever a PROMISING verdict hides
a rule scoring under 20% of its maximum, an explicit ⚠️ Catatan
caution naming those rules: a green total must never dress a
warning-shaped zero up as good news.

### As an operator: putting a bot online

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its
   token.
2. Set the token (and, for live mode, your CoinGecko key) in the
   environment or `.env`:

```bash
SCOUT_TELEGRAM_BOT_TOKEN=<your bot token>
COINGECKO_API_KEY=<your key>          # live mode only
```

3. Optionally restrict who may use the bot:

```bash
SCOUT_TELEGRAM_ALLOWED_CHATS=123456789,-1001234567890
```

   Leave it unset and the bot is **open**: anyone who finds it can run
   checks against your CoinGecko quota (the client still self-limits
   to 400 RPM and the per-chat cooldown applies, but the quota is
   yours). Set it for anything beyond a public demo.
4. Run it on any always-on host:

```bash
python3 scout.py bot --mode live
```

The bot long-polls Telegram — no public webhook, port, or domain is
needed — and shuts down cleanly on SIGTERM. The same token also powers
watch-mode briefs (§7) if you set `SCOUT_TELEGRAM_CHAT_ID`. Offline,
`python3 scout.py bot --mode fixture` runs the identical bot logic
against the synthetic fixture data — that is how it is tested — and
the on-chain line then honestly reads "tidak tersedia — skipped in
fixture mode".

## 10. Configuration reference

All configuration is environment variables (or a local `.env` copied
from `.env.example`). Flags like `--report-dir` and `--limit` override
the matching variable for a single run.

| Variable | Plain-English meaning |
|---|---|
| `COINGECKO_API_KEY` | Your CoinGecko API key. Required for live mode; fixture mode ignores it. |
| `COINGECKO_KEY_KIND` | `demo` or `pro` — selects which auth header the key is sent in (`x-cg-demo-api-key` vs `x-cg-pro-api-key`). Match it to your key type. |
| `COINGECKO_BASE_URL` | API root override. Pro keys use `https://pro-api.coingecko.com/api/v3`; the default is the public host. |
| `SCOUT_NETWORK` | Network slug used in API paths. This build is made for `solana` (the default). |
| `SCOUT_INTERVAL_SECONDS` | Default watch-mode interval between scans (default 900 = 15 min). |
| `SCOUT_REPORT_DIR` | Default folder reports are written to (default `reports`). |
| `SCOUT_MAX_POOLS` | Default number of pools audited per scan (default 10). |
| `SCOUT_RATE_LIMIT_RPM` | Client-side request ceiling in requests/minute (default 400; the Analyst ceiling is 500). Lower it if you share a key. |
| `SOLANA_RPC_URL` | Solana JSON-RPC endpoint for the on-chain verification reads (default: the public mainnet endpoint). A dedicated endpoint removes the public rate limits. |
| `SCOUT_ONCHAIN_VERIFY` | Set to `off` to disable the Solana RPC verification layer entirely (reports then show it as disabled). |
| `SCOUT_TELEGRAM_BOT_TOKEN` | Bot token (from @BotFather). Powers watch-mode Telegram briefs (delivery is off unless this **and** the chat id are both set) **and** the Telegram bot of §9, where it is required. The token is read from the environment only and never logged. |
| `SCOUT_TELEGRAM_CHAT_ID` | The Telegram chat (or group/channel) id that watch-mode briefs are posted to. |
| `SCOUT_TELEGRAM_ALLOWED_CHATS` | Optional allowlist for the Telegram bot (§9): comma-separated chat ids allowed to use it. Unset = the bot answers anyone who finds it, and every check spends your CoinGecko quota. |

## 11. Troubleshooting

**Live mode refuses to start.**
Exit code 2, with this exact message:

```
error: Live mode needs COINGECKO_API_KEY. Copy .env.example to .env and fill in your CoinGecko API key, or run with --mode fixture to try the agent offline on synthetic test data.
```

Do what it says: `cp .env.example .env`, paste your key, and make sure
`COINGECKO_KEY_KIND` matches your key type (`demo` vs `pro` — a mismatch
is the most common cause of auth errors once a key *is* set; Pro keys
also need the Pro base URL, §10).

**`check` says it cannot resolve my address.**
Exit code 2 with an explanatory error. In fixture mode only the three
synthetic fixture tokens exist, so a real mint returns "not in the
fixture pool sets" — use `--mode live` for real addresses. In live mode,
double-check the address is a Solana token mint (or a pool the API
indexes) and paste it without whitespace.

**The report's holder cross-check says "unavailable".**
That is the free public Solana RPC throttling the largest-accounts
call (§6). It is disclosed in the report, never estimated, and it does
not affect the score. Remedies: set `SOLANA_RPC_URL` to a dedicated
endpoint, or accept the gap; set `SCOUT_ONCHAIN_VERIFY=off` if you don't
want the layer at all.

**CoinGecko rate limits / failed requests.**
The client already self-limits (400 RPM) and retries with backoff and
`Retry-After`. If an endpoint still fails, the affected token's metrics
are disclosed as unavailable (the rules that needed them score 0), the
failure is logged, and the scan completes for the remaining tokens. If
you share a key across tools, lower `SCOUT_RATE_LIMIT_RPM`.

**Where do the logs go?**
Structured JSON-lines on **stdout** for `scan` / `watch` / `check` —
one object per event (`scan_started`, `token_assembled`,
`scan_completed`, errors) with timestamps and scan ids; pipe stdout to a
file if you want an audit trail. In `mcp` mode logs go to **stderr**
instead, keeping stdout clean for the protocol. Human summaries (the
verdict lines) are printed after the log lines on the terminal.

**My fixture numbers differ from this tutorial or the committed sample.**
They shouldn't: fixture mode is fully reproducible — repeated runs are
byte-identical and match `docs/sample-output/` exactly (SOLPUP 100.0,
MOONCAT 55.7, RUGLET 8.3). If your numbers differ, you are almost
certainly looking at live-mode output (real data, which moves) or at a
stale report folder from an earlier run — re-run with an explicit
`--report-dir` to a fresh folder and compare again.

## 12. Honest limits

> - **PROMISING is not a buy signal.** It means "passed this published
>   rule screen at this moment" — a triage result that earns a token
>   *deeper human research*, not your money. Nothing here is financial
>   advice.
> - **Point-in-time data.** Every figure is as of the fetch timestamp in
>   its provenance table. Reserves, holders, and prices move — two reads
>   minutes apart already differ slightly.
> - **The score sees only market structure.** Holder concentration,
>   liquidity, flow, and price path. It knows nothing about a team's
>   honesty, a contract's code, or social sentiment.
> - **The on-chain layer is best-effort on free infrastructure.** The
>   public Solana RPC throttles holder reads; the report discloses the
>   gap rather than filling it (a dedicated `SOLANA_RPC_URL` fixes it).
> - **Fixture mode is synthetic.** It demonstrates and tests the
>   pipeline; it says nothing about any real token.

---

*Data provided by CoinGecko API. Reports are automated research, not
financial advice.*
