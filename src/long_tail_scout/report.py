"""Report generation: per-token due-diligence reports + a scan index.

Every report carries:
- the verdict and total score,
- one row per scoring rule: points, the observed value, the explanation, and
  the provenance (source endpoint + fetch timestamp) of the numbers behind it,
- hard flags, when any fired,
- a CoinGecko attribution line (required wherever CoinGecko data is shown).

In fixture mode every page is labelled as synthetic offline test data.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

from .errors import ScoutError
from .models import ScoreResult, TokenCandidate
from .scoring import VERDICT_AVOID, VERDICT_PROMISING, VERDICT_WATCH

ATTRIBUTION = (
    'Data provided by <a href="https://www.coingecko.com/en/api">CoinGecko API</a>. '
    "This report is automated research, not financial advice."
)
ATTRIBUTION_MD = (
    "Data provided by [CoinGecko API](https://www.coingecko.com/en/api). "
    "This report is automated research, not financial advice."
)

VERDICT_EMOJI = {VERDICT_PROMISING: "🟢", VERDICT_WATCH: "🟡", VERDICT_AVOID: "🔴"}
VERDICT_CLASS = {VERDICT_PROMISING: "promising", VERDICT_WATCH: "watch", VERDICT_AVOID: "avoid"}

DEFAULT_SOURCE_LABEL = "Newest Solana pools"

_STALE_REPORT_RE = re.compile(r"-[A-Za-z0-9]{8}\.(?:html|md)$")


def _fmt_usd(value: object) -> str:
    if value is None:
        return "n/a"
    v = float(value)  # type: ignore[arg-type]
    if v >= 1_000_000:
        return f"${v / 1_000_000:.2f}M"
    if v >= 1_000:
        return f"${v / 1_000:.1f}k"
    return f"${v:,.0f}"


def _fmt_pct(value: object) -> str:
    return "n/a" if value is None else f"{float(value):.1f}%"  # type: ignore[arg-type]


def _fmt_supply(value: object) -> str:
    if value is None:
        return "n/a"
    text = f"{float(value):,.2f}"  # type: ignore[arg-type]
    return text.rstrip("0").rstrip(".") if "." in text else text


ONCHAIN_DISCLAIMER = (
    "Read directly from the Solana blockchain via JSON-RPC, independent of "
    "CoinGecko. Reported signals only — these facts are NOT inputs to the "
    "score above."
)


def _onchain_markdown(candidate: TokenCandidate) -> list[str]:
    """The 'On-chain verification (Solana RPC)' section, or [] when absent."""
    oc = candidate.onchain
    if oc is None:
        return []
    lines = ["## On-chain verification (Solana RPC)", ""]
    if not oc.available:
        lines += [
            f"Unavailable for this token: {oc.error}. "
            "The score above does not depend on this layer.",
            "",
        ]
        return lines
    lines += [
        f"*{ONCHAIN_DISCLAIMER}*",
        "",
        f"- **Mint authority:** {oc.mint_authority_label()}",
        f"- **Freeze authority:** {oc.freeze_authority_label()}",
        f"- **Decimals:** {oc.decimals}",
        f"- **Total supply (on-chain):** {_fmt_supply(oc.supply_ui)} {candidate.symbol}",
    ]
    if oc.largest_top10_pct is not None:
        lines.append(
            f"- **Largest accounts (on-chain):** top-1 {_fmt_pct(oc.largest_top1_pct)} · "
            f"top-10 {_fmt_pct(oc.largest_top10_pct)} of supply"
        )
    if oc.crosscheck:
        lines.append(f"- **Holder cross-check:** {oc.crosscheck}")
    if oc.error:
        lines.append(f"- **Partial read:** {oc.error}")
    slot = f" · slot {oc.slot}" if oc.slot is not None else ""
    lines += [
        f"- **Provenance:** Solana JSON-RPC `{oc.endpoint}`{slot} · read at {oc.fetched_at}",
        "",
    ]
    return lines


def _onchain_html(candidate: TokenCandidate) -> str:
    oc = candidate.onchain
    if oc is None:
        return ""
    if not oc.available:
        body = (
            f"<p>Unavailable for this token: {html.escape(oc.error)}. "
            "The score above does not depend on this layer.</p>"
        )
        return (
            '<div class="card"><h2 style="margin-top:0">On-chain verification (Solana RPC)</h2>'
            f"{body}</div>"
        )
    rows = [
        ("Mint authority", oc.mint_authority_label()),
        ("Freeze authority", oc.freeze_authority_label()),
        ("Decimals", str(oc.decimals)),
        ("Total supply (on-chain)", f"{_fmt_supply(oc.supply_ui)} {candidate.symbol}"),
    ]
    if oc.largest_top10_pct is not None:
        rows.append(
            (
                "Largest accounts (on-chain)",
                f"top-1 {_fmt_pct(oc.largest_top1_pct)} · top-10 {_fmt_pct(oc.largest_top10_pct)} of supply",
            )
        )
    if oc.crosscheck:
        rows.append(("Holder cross-check", oc.crosscheck))
    if oc.error:
        rows.append(("Partial read", oc.error))
    slot = f" · slot {oc.slot}" if oc.slot is not None else ""
    rows.append(
        ("Provenance", f"Solana JSON-RPC {oc.endpoint}{slot} · read at {oc.fetched_at}")
    )
    body_rows = "\n".join(
        f"<tr><td>{html.escape(k)}</td><td>{html.escape(v)}</td></tr>" for k, v in rows
    )
    return (
        '<div class="card"><h2 style="margin-top:0">On-chain verification (Solana RPC)</h2>'
        f'<p class="sub">{html.escape(ONCHAIN_DISCLAIMER)}</p>'
        f"<table class=\"zebra\">{body_rows}</table></div>"
    )


def verdict_reason(score: ScoreResult) -> str:
    """One sentence a reader can verify against the published thresholds."""
    if score.hard_flags:
        return (
            f"Score {score.total:.1f}/100, but capped at AVOID by "
            f"{len(score.hard_flags)} hard flag(s) — a hard flag overrides points."
        )
    if score.verdict == VERDICT_PROMISING:
        return f"Score {score.total:.1f}/100 clears the 70-point PROMISING bar with no hard flags."
    if score.verdict == VERDICT_WATCH:
        return (
            f"Score {score.total:.1f}/100 sits in the 45–69 WATCH band: no hard flags, "
            "but not enough strength for PROMISING."
        )
    return f"Score {score.total:.1f}/100 is below the 45-point WATCH floor."


def top_signal(score: ScoreResult) -> str:
    """The single most decision-relevant fact about this token.

    A hard flag outranks everything; otherwise the weakest-scoring rule is
    the binding constraint on the verdict, so its observation is the signal.
    """
    if score.hard_flags:
        return score.hard_flags[0]
    scored = [r for r in score.rules if r.max_points > 0]
    if not scored:
        return ""
    weakest = min(scored, key=lambda r: r.points / r.max_points)
    return f"{weakest.title}: {weakest.observed}"


@dataclass
class TokenReport:
    candidate: TokenCandidate
    score: ScoreResult
    md_path: Path
    html_path: Path


def _slug(candidate: TokenCandidate) -> str:
    symbol = "".join(ch if ch.isalnum() else "-" for ch in candidate.symbol).strip("-").lower()
    return f"{symbol or 'token'}-{candidate.token_address[:8]}"


def _mode_banner(mode_label: str) -> str:
    if mode_label == "fixture":
        return (
            "OFFLINE FIXTURE MODE — this report was generated from synthetic test "
            "data in the repo's fixtures/ folder. It is NOT live market data."
        )
    return ""


def render_token_markdown(
    candidate: TokenCandidate,
    score: ScoreResult,
    *,
    mode_label: str,
    generated_at: str,
    source_label: str = DEFAULT_SOURCE_LABEL,
) -> str:
    banner = _mode_banner(mode_label)
    lines = [
        f"# {VERDICT_EMOJI[score.verdict]} {candidate.name} ({candidate.symbol}) — {score.verdict}",
        "",
    ]
    if banner:
        lines += [f"> ⚠️ **{banner}**", ""]
    lines += [
        f"- **Total score:** {score.total:.1f} / 100",
        f"- **Verdict:** {score.verdict}",
        f"- **Why this verdict:** {verdict_reason(score)}",
        f"- **Scan source:** {source_label} ({mode_label} data)",
        f"- **Token (Solana):** `{candidate.token_address}`",
        f"- **Pool (Solana):** `{candidate.pool_address}`",
        f"- **Report generated:** {generated_at}",
        "",
    ]
    if score.hard_flags:
        lines += ["## ⛔ Hard flags", ""]
        lines += [f"- {flag}" for flag in score.hard_flags]
        lines += [""]
    if candidate.notes:
        lines += ["## Cross-checks", ""]
        lines += [f"- {note}" for note in candidate.notes]
        lines += [""]
    lines += _onchain_markdown(candidate)
    lines += [
        "## Scoring breakdown",
        "",
        "| Rule | Points | Observed | Why |",
        "|---|---|---|---|",
    ]
    for rule in score.rules:
        observed = rule.observed.replace("|", "/")
        why = rule.explanation.replace("|", "/")
        lines.append(f"| {rule.title} | {rule.points:.1f} / {rule.max_points:.0f} | {observed} | {why} |")
    lines += ["", "## Data provenance", "", "| Metric | Source endpoint | Fetched at (UTC) |", "|---|---|---|"]
    for key, metric in sorted(candidate.metrics.items()):
        lines.append(f"| {key} | `{metric.endpoint}` | {metric.fetched_at} |")
    lines += ["", "---", ATTRIBUTION_MD, ""]
    return "\n".join(lines)


_CSS = """
:root{--bg:#0b0e13;--card:#141a22;--card2:#1a222d;--line:#2b3542;--text:#e8eef4;--muted:#93a2b1;
--green:#2ea043;--amber:#d29922;--red:#f85149;--accent:#8a63d2}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;line-height:1.45}
.wrap{max-width:980px;margin:0 auto;padding:30px 18px 52px}
header{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;
border-bottom:2px solid var(--accent);padding-bottom:12px}
h1{font-size:25px;margin:0}h2{font-size:17px}
.sub{color:var(--muted);font-size:13px}
.banner{background:#3a2d04;border:1px solid var(--amber);color:#f0d48a;border-radius:8px;
padding:10px 14px;font-size:13px;margin:16px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:16px 0}
.badge{display:inline-block;padding:3px 11px;border-radius:999px;font-weight:700;font-size:13px;color:#fff;
letter-spacing:.02em}
.badge.promising{background:var(--green)}.badge.watch{background:var(--amber);color:#1c1c1c}
.badge.avoid{background:var(--red)}
.score{font-size:38px;font-weight:800;line-height:1}
.bar{height:10px;background:#21262d;border-radius:6px;overflow:hidden;margin-top:10px}
.bar>div{height:100%;border-radius:6px}
.minibar{height:6px;background:#21262d;border-radius:4px;overflow:hidden;width:110px;margin-top:4px}
.minibar>div{height:100%;border-radius:4px}
.why{margin-top:12px;font-size:13.5px;color:var(--muted)}
.glance{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-top:16px}
.glance .g{background:var(--card2);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.glance .k{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
.glance .v{font-size:17px;font-weight:700;margin-top:2px}
.chips{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
.chip{border:1px solid var(--line);background:var(--card2);border-radius:999px;padding:5px 13px;
font-size:13.5px;font-weight:600}
.chip .n{font-size:16px;font-weight:800}
.chip.promising{border-color:var(--green)}.chip.watch{border-color:var(--amber)}.chip.avoid{border-color:var(--red)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{border-bottom:1px solid var(--line);padding:8px 6px;text-align:left;vertical-align:top}
table.breakdown{table-layout:fixed}
table.breakdown td.src{font-size:11.5px;color:var(--muted);word-break:break-all;line-height:1.5}
.zebra tr:nth-child(even){background:rgba(255,255,255,.025)}
th{color:var(--muted);font-weight:600}
code{font-size:12px;color:#a5d6ff;word-break:break-all}
.flags{border:1px solid var(--red);background:#2d1214;border-radius:8px;padding:10px 14px;margin:16px 0}
footer{color:var(--muted);font-size:12.5px;margin-top:28px;border-top:1px solid var(--line);padding-top:12px}
a{color:#58a6ff;text-decoration:none}a:hover{text-decoration:underline}
"""


def _bar_color(verdict: str) -> str:
    return {VERDICT_PROMISING: "var(--green)", VERDICT_WATCH: "var(--amber)", VERDICT_AVOID: "var(--red)"}[verdict]


def _age_label(candidate: TokenCandidate, generated_at: str) -> str:
    import datetime as dt

    created = candidate.value("pool_created_at")
    if not created:
        return "n/a"
    try:
        created_dt = dt.datetime.fromisoformat(str(created).replace("Z", "+00:00"))
        now_dt = dt.datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
    except ValueError:
        return "n/a"
    hours = max(0.0, (now_dt - created_dt).total_seconds() / 3600.0)
    if hours >= 48:
        return f"{hours / 24:.1f} days"
    if hours >= 1:
        return f"{hours:.1f} h"
    return f"{hours * 60:.0f} min"


def _glance_html(candidate: TokenCandidate, generated_at: str) -> str:
    buys, sells = candidate.value("buys_h24"), candidate.value("sells_h24")
    flow = "n/a" if buys is None or sells is None else f"{int(buys)} / {int(sells)}"
    cells = (
        ("Pool reserve", _fmt_usd(candidate.value("reserve_usd"))),
        ("Top-10 holders", _fmt_pct(candidate.value("top10_pct"))),
        ("Volume 24h", _fmt_usd(candidate.value("volume_h24_usd"))),
        ("Drawdown 24h", _fmt_pct(candidate.value("max_drawdown_24h_pct"))),
        ("Buys / sells 24h", flow),
        ("Pool age", _age_label(candidate, generated_at)),
    )
    inner = "".join(
        f'<div class="g"><div class="k">{html.escape(k)}</div>'
        f'<div class="v">{html.escape(v)}</div></div>'
        for k, v in cells
    )
    return f'<div class="glance">{inner}</div>'


def render_token_html(
    candidate: TokenCandidate,
    score: ScoreResult,
    *,
    mode_label: str,
    generated_at: str,
    source_label: str = DEFAULT_SOURCE_LABEL,
) -> str:
    banner = _mode_banner(mode_label)
    def _src_cell(sources: list[str]) -> str:
        # Endpoint only — fetch timestamps live in the provenance table below.
        endpoints = [s.split(" @ ")[0] for s in sources]
        return "<br>".join(html.escape(e) for e in endpoints) or "—"

    rules_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(r.title)}</td>"
        f"<td><strong>{r.points:.1f}</strong> / {r.max_points:.0f}"
        f"<div class=\"minibar\" style=\"width:100%\">"
        f"<div style=\"width:{(r.points / r.max_points * 100 if r.max_points else 0):.0f}%;"
        f"background:var(--accent)\"></div></div></td>"
        f"<td>{html.escape(r.observed)}</td>"
        f"<td>{html.escape(r.explanation)}</td>"
        f"<td class=\"src\">{_src_cell(r.sources)}</td>"
        "</tr>"
        for r in score.rules
    )
    prov_rows = "\n".join(
        f"<tr><td>{html.escape(k)}</td><td><code>{html.escape(m.endpoint)}</code></td>"
        f"<td>{html.escape(m.fetched_at)}</td></tr>"
        for k, m in sorted(candidate.metrics.items())
    )
    flags_html = ""
    if score.hard_flags:
        items = "".join(f"<li>{html.escape(f)}</li>" for f in score.hard_flags)
        flags_html = f'<div class="flags"><strong>⛔ Hard flags</strong><ul>{items}</ul></div>'
    notes_html = ""
    if candidate.notes:
        items = "".join(f"<li>{html.escape(n)}</li>" for n in candidate.notes)
        notes_html = (
            f'<div class="card"><h2 style="margin-top:0">Cross-checks &amp; selection</h2>'
            f"<ul>{items}</ul></div>"
        )
    banner_html = f'<div class="banner">⚠️ {html.escape(banner)}</div>' if banner else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(candidate.symbol)} due diligence — Long Tail Scout</title>
<style>{_CSS}</style></head>
<body><div class="wrap">
<header><h1>🔍 Long Tail Scout — due diligence</h1><div class="sub">{html.escape(source_label)} · {html.escape(mode_label)} data · Generated {html.escape(generated_at)}</div></header>
{banner_html}
<div class="card">
<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
<div><div style="font-size:21px;font-weight:700">{html.escape(candidate.name)} ({html.escape(candidate.symbol)})</div>
<div class="sub">Token <code>{html.escape(candidate.token_address)}</code><br>Pool <code>{html.escape(candidate.pool_address)}</code> · Solana</div></div>
<div style="text-align:right"><div class="score">{score.total:.1f}<span style="font-size:16px;color:var(--muted)"> / 100</span></div>
<span class="badge {VERDICT_CLASS[score.verdict]}">{score.verdict}</span></div></div>
<div class="bar"><div style="width:{score.total:.0f}%;background:{_bar_color(score.verdict)}"></div></div>
<div class="why"><strong>Why this verdict:</strong> {html.escape(verdict_reason(score))}</div>
{_glance_html(candidate, generated_at)}
</div>
{flags_html}
{notes_html}
{_onchain_html(candidate)}
<div class="card"><h2 style="margin-top:0">Scoring breakdown</h2>
<table class="zebra breakdown"><colgroup><col style="width:13%"><col style="width:11%">
<col style="width:19%"><col style="width:28%"><col style="width:29%"></colgroup>
<tr><th>Rule</th><th>Points</th><th>Observed</th><th>Why</th><th>Source endpoint</th></tr>
{rules_rows}</table></div>
<div class="card"><h2 style="margin-top:0">Data provenance</h2>
<p class="sub">Every number above traces to the CoinGecko API response listed here — no estimated figures.</p>
<table class="zebra"><tr><th>Metric</th><th>Source endpoint</th><th>Fetched at (UTC)</th></tr>
{prov_rows}</table></div>
<footer>{ATTRIBUTION}</footer>
</div></body></html>
"""


def render_index_html(
    reports: list[TokenReport],
    *,
    mode_label: str,
    generated_at: str,
    source_label: str = DEFAULT_SOURCE_LABEL,
) -> str:
    banner = _mode_banner(mode_label)
    banner_html = f'<div class="banner">⚠️ {html.escape(banner)}</div>' if banner else ""
    counts = {v: 0 for v in (VERDICT_PROMISING, VERDICT_WATCH, VERDICT_AVOID)}
    for r in reports:
        counts[r.score.verdict] = counts.get(r.score.verdict, 0) + 1
    chips = "".join(
        f'<span class="chip {VERDICT_CLASS[v]}"><span class="n">{counts[v]}</span> {v}</span>'
        for v in (VERDICT_PROMISING, VERDICT_WATCH, VERDICT_AVOID)
    )
    rows = "\n".join(
        "<tr>"
        f"<td><a href=\"{html.escape(r.html_path.name)}\"><strong>{html.escape(r.candidate.symbol)}</strong></a></td>"
        f"<td>{html.escape(r.candidate.name)}</td>"
        f"<td><strong>{r.score.total:.1f}</strong>"
        f"<div class=\"minibar\"><div style=\"width:{r.score.total:.0f}%;"
        f"background:{_bar_color(r.score.verdict)}\"></div></div></td>"
        f"<td><span class=\"badge {VERDICT_CLASS[r.score.verdict]}\">{r.score.verdict}</span></td>"
        f"<td>{html.escape(top_signal(r.score))}</td>"
        f"<td>{html.escape(r.candidate.onchain.index_badge() if r.candidate.onchain else '—')}</td>"
        "</tr>"
        for r in reports
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Long Tail Scout — scan results</title><style>{_CSS}</style></head>
<body><div class="wrap">
<header><h1>🔍 Long Tail Scout — scan results</h1><div class="sub">{html.escape(source_label)} · {html.escape(mode_label)} data · Generated {html.escape(generated_at)}</div></header>
{banner_html}
<div class="card">
<div style="font-size:16px"><strong>{len(reports)} tokens audited</strong> <span class="sub">— each verdict is re-derivable from the per-token report: published rules, observed values, and the CoinGecko endpoint behind every number.</span></div>
<div class="chips">{chips}</div>
</div>
<div class="card"><table class="zebra"><tr><th>Symbol</th><th>Name</th><th>Score</th><th>Verdict</th><th>Top signal</th><th>On-chain (Solana RPC, reported only)</th></tr>
{rows}</table></div>
<footer>{ATTRIBUTION}</footer>
</div></body></html>
"""


def render_watchlist_markdown(
    reports: list[TokenReport],
    *,
    mode_label: str,
    generated_at: str,
    source_label: str = DEFAULT_SOURCE_LABEL,
) -> str:
    banner = _mode_banner(mode_label)
    lines = ["# 🔍 Long Tail Scout — watchlist", ""]
    if banner:
        lines += [f"> ⚠️ **{banner}**", ""]
    lines += [
        f"Generated: {generated_at} · Source: {source_label} ({mode_label} data)",
        "",
        "| Verdict | Token | Score | Top signal | Report |",
        "|---|---|---|---|---|",
    ]
    for r in reports:
        top = top_signal(r.score).replace("|", "/")
        lines.append(
            f"| {VERDICT_EMOJI[r.score.verdict]} {r.score.verdict} | {r.candidate.name} ({r.candidate.symbol}) "
            f"| {r.score.total:.1f} | {top} | [{r.md_path.name}]({r.md_path.name}) |"
        )
    lines += ["", "---", ATTRIBUTION_MD, ""]
    return "\n".join(lines)


def write_reports(
    scored: list[tuple[TokenCandidate, ScoreResult]],
    report_dir: Path,
    *,
    mode_label: str,
    generated_at: str,
    source_label: str = DEFAULT_SOURCE_LABEL,
) -> list[TokenReport]:
    """Write a scan's reports, or raise ScoutError if the OS refuses.

    Output-path failures are user errors, not crashes: a --report-dir
    pointing at an existing file (or an unwritable location) must reach
    the CLI as a clean exit-2 `error: …`, never a traceback (audit
    round 3, R3-04). Only OSError is converted — programming errors
    inside the renderers still surface as themselves.
    """
    try:
        return _write_reports(
            scored,
            report_dir,
            mode_label=mode_label,
            generated_at=generated_at,
            source_label=source_label,
        )
    except OSError as exc:
        raise ScoutError(f"cannot write reports to {report_dir}: {exc}") from exc


def _write_reports(
    scored: list[tuple[TokenCandidate, ScoreResult]],
    report_dir: Path,
    *,
    mode_label: str,
    generated_at: str,
    source_label: str = DEFAULT_SOURCE_LABEL,
) -> list[TokenReport]:
    report_dir.mkdir(parents=True, exist_ok=True)
    # The report dir is a per-scan snapshot: drop per-token files from older
    # scans (they match the slug pattern "<symbol>-<address[:8]>.html|.md")
    # so the folder never shows reports the current index does not list.
    # index.html / watchlist.md are regenerated below and never deleted here.
    for existing in report_dir.iterdir():
        if existing.is_file() and _STALE_REPORT_RE.search(existing.name):
            existing.unlink()
    reports: list[TokenReport] = []
    ordered = sorted(scored, key=lambda pair: pair[1].total, reverse=True)
    for candidate, score in ordered:
        slug = _slug(candidate)
        md_path = report_dir / f"{slug}.md"
        html_path = report_dir / f"{slug}.html"
        md_path.write_text(
            render_token_markdown(
                candidate, score, mode_label=mode_label, generated_at=generated_at,
                source_label=source_label,
            ),
            encoding="utf-8",
        )
        html_path.write_text(
            render_token_html(
                candidate, score, mode_label=mode_label, generated_at=generated_at,
                source_label=source_label,
            ),
            encoding="utf-8",
        )
        reports.append(TokenReport(candidate=candidate, score=score, md_path=md_path, html_path=html_path))
    (report_dir / "index.html").write_text(
        render_index_html(
            reports, mode_label=mode_label, generated_at=generated_at, source_label=source_label
        ),
        encoding="utf-8",
    )
    (report_dir / "watchlist.md").write_text(
        render_watchlist_markdown(
            reports, mode_label=mode_label, generated_at=generated_at, source_label=source_label
        ),
        encoding="utf-8",
    )
    return reports
