"""Transparent scoring engine.

Every rule is a small pure function: observed CoinGecko metrics in, points and
a plain-language explanation out. The weights and thresholds below ARE the
methodology — they are published in the README so anyone can reproduce a
verdict by hand from the same API responses.

Design principles behind the rules:
- Holder concentration is the single strongest early-warning signal for new
  tokens: when a handful of wallets control most of the supply, every other
  metric can be manufactured. It carries the largest weight.
- Liquidity is an exit question, not a vanity metric: what matters is whether
  a buyer can get out (absolute depth) and how thin the exit is relative to
  the token's valuation (reserve / FDV).
- Extreme volume relative to liquidity is treated as churn risk, not health:
  healthy discovery trades in a band; manufactured volume does not.
- A collapsing price path (large drawdown from the 24 h peak) signals that
  liquidity or demand is already leaving.
- Missing data scores zero for that rule and is stated in the report. The
  agent never fills gaps with invented numbers.
"""

from __future__ import annotations

import datetime as dt
import math

from .models import RuleResult, ScoreResult, TokenCandidate

VERDICT_PROMISING = "PROMISING"
VERDICT_WATCH = "WATCH"
VERDICT_AVOID = "AVOID"

# Verdict thresholds (total score out of 100).
PROMISING_MIN = 70.0
WATCH_MIN = 45.0

# Hard-flag thresholds: these cap the verdict no matter how many points accrue.
TOP1_AVOID_PCT = 50.0  # one wallet holding >= half the supply
MIN_VIABLE_RESERVE_USD = 2_000.0  # below this there is effectively no exit


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _num(candidate: TokenCandidate, key: str) -> float | None:
    """A scoring metric as a finite, non-negative float — or None.

    Sanitization boundary (audit round 2, D3): a value that is missing,
    non-numeric, non-finite (NaN / ±Inf) or negative is invalid data, and
    invalid data is treated exactly like missing data — the rule scores 0
    and discloses it. Garbage must never reach a comparison or earn points:
    Python's json module accepts NaN literals, so a malformed upstream
    payload could otherwise fail every comparison open (NaN >= x is False,
    NaN < x is False) and score PROMISING on nonsense. No scoring metric
    can legitimately be negative, so negatives fail closed here too.
    """
    value = candidate.value(key)
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _fmt_usd_exact(value: float) -> str:
    """Exact dollar figure for hard-flag text (audit round 2, D13): cents
    are shown when they matter, so $1,999.99 is never rounded up to the
    $2,000 floor it falls below."""
    if value == int(value):
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def _linear(value: float, good: float, bad: float, max_points: float) -> float:
    """Full points at `good`, zero at `bad`, linear between (either direction)."""
    if good == bad:
        return max_points
    fraction = (value - bad) / (good - bad)
    return round(_clamp(fraction, 0.0, 1.0) * max_points, 2)


def _sources(candidate: TokenCandidate, *keys: str) -> list[str]:
    labels: list[str] = []
    for key in keys:
        metric = candidate.metric(key)
        if metric is not None:
            labels.append(metric.source_label())
    return labels


def _missing(rule_id: str, title: str, max_points: float, what: str) -> RuleResult:
    return RuleResult(
        rule_id=rule_id,
        title=title,
        points=0.0,
        max_points=max_points,
        observed=f"{what}: data unavailable",
        explanation=(
            f"The CoinGecko response did not include {what}, so this rule scores 0. "
            "Missing data is reported, never estimated."
        ),
        sources=[],
    )


def rule_holder_concentration(c: TokenCandidate) -> RuleResult:
    max_points = 25.0
    top10 = _num(c, "top10_pct")
    top1 = _num(c, "top1_pct")
    if top10 is None:
        return _missing("holder_concentration", "Holder concentration", max_points, "top-holder data")
    points = _linear(top10, good=25.0, bad=70.0, max_points=max_points)
    # Audit round 2, D1: a missing top-1 share is disclosed as unavailable —
    # never rendered as an invented "0.0%". (Points are driven by top-10,
    # the metric this rule actually scores.)
    top1_text = f"{top1:.1f}%" if top1 is not None else "data unavailable"
    return RuleResult(
        rule_id="holder_concentration",
        title="Holder concentration",
        points=points,
        max_points=max_points,
        observed=f"top-10 holders control {top10:.1f}% of supply; largest wallet {top1_text}",
        explanation=(
            "Concentrated supply can be dumped or used to fake every other metric. "
            "Full points at <=25% held by the top 10, zero at >=70%."
        ),
        sources=_sources(c, "top10_pct", "top1_pct"),
    )


def rule_liquidity_depth(c: TokenCandidate) -> RuleResult:
    max_points = 20.0
    reserve = _num(c, "reserve_usd")
    if reserve is None:
        return _missing("liquidity_depth", "Liquidity depth", max_points, "pool reserve")
    points = _linear(reserve, good=250_000.0, bad=5_000.0, max_points=max_points)
    return RuleResult(
        rule_id="liquidity_depth",
        title="Liquidity depth",
        points=points,
        max_points=max_points,
        observed=f"pool reserve ${reserve:,.0f}",
        explanation=(
            "Reserve depth is the exit door. Full points at >=$250k, zero at <=$5k — "
            "below that, ordinary sell orders move the price violently."
        ),
        sources=_sources(c, "reserve_usd"),
    )


def rule_liquidity_vs_valuation(c: TokenCandidate) -> RuleResult:
    max_points = 10.0
    reserve, fdv = _num(c, "reserve_usd"), _num(c, "fdv_usd")
    if reserve is None or not fdv:
        return _missing(
            "liquidity_vs_valuation", "Liquidity vs valuation", max_points, "reserve/FDV pair"
        )
    ratio = reserve / fdv * 100.0
    points = _linear(ratio, good=10.0, bad=1.0, max_points=max_points)
    return RuleResult(
        rule_id="liquidity_vs_valuation",
        title="Liquidity vs valuation",
        points=points,
        max_points=max_points,
        observed=f"reserve is {ratio:.2f}% of FDV (${fdv:,.0f})",
        explanation=(
            "A token valued far above its pool depth has a paper valuation: the exit "
            "is a fraction of the headline number. Full points at >=10%, zero at <=1%."
        ),
        sources=_sources(c, "reserve_usd", "fdv_usd"),
    )


def rule_turnover(c: TokenCandidate) -> RuleResult:
    max_points = 15.0
    volume, reserve = _num(c, "volume_h24_usd"), _num(c, "reserve_usd")
    # Audit round 2, D2: the disclosure names the metric that is ACTUALLY
    # missing — volume and reserve are separate guards, not one canned string.
    if volume is None:
        return _missing("turnover", "Volume / liquidity turnover", max_points, "24h volume")
    if not reserve:
        return _missing("turnover", "Volume / liquidity turnover", max_points, "pool reserve")
    turnover = volume / reserve
    if turnover <= 0.0:
        # Owner decision (audit round 2, D7): zero 24h volume earns zero
        # turnover points — no trades means no turnover credit. The rest of
        # the curve (near-zero-but-nonzero = 2.0) is unchanged.
        points, note = 0.0, "no trading at all in 24h: the pool is dead"
    elif turnover < 0.1:
        points, note = 2.0, "near-zero trading: the pool is effectively dead"
    elif turnover <= 5.0:
        points, note = max_points, "inside the healthy discovery band (0.1x-5x)"
    elif turnover <= 15.0:
        points, note = 7.0, "elevated churn: interest is real but speculative"
    else:
        points, note = 0.0, "extreme churn relative to depth: consistent with manufactured volume"
    return RuleResult(
        rule_id="turnover",
        title="Volume / liquidity turnover",
        points=points,
        max_points=max_points,
        observed=f"24h volume ${volume:,.0f} = {turnover:.2f}x the reserve; {note}",
        explanation=(
            "Turnover compares trading activity with the depth that must absorb it. "
            "Both silence and frenzy are penalised; organic discovery sits between."
        ),
        sources=_sources(c, "volume_h24_usd", "reserve_usd"),
    )


def rule_pool_age(c: TokenCandidate, now: dt.datetime | None = None) -> RuleResult:
    max_points = 10.0
    created = c.value("pool_created_at")
    if not created:
        return _missing("pool_age", "Pool age", max_points, "pool creation time")
    try:
        created_dt = dt.datetime.fromisoformat(str(created).replace("Z", "+00:00"))
    except ValueError:
        return _missing("pool_age", "Pool age", max_points, "a parseable pool creation time")
    now = now or dt.datetime.now(dt.timezone.utc)
    age_hours = max(0.0, (now - created_dt).total_seconds() / 3600.0)
    points = _linear(age_hours, good=72.0, bad=1.0, max_points=max_points)
    return RuleResult(
        rule_id="pool_age",
        title="Pool age",
        points=points,
        max_points=max_points,
        observed=f"pool age {age_hours:.1f} hours",
        explanation=(
            "Time is the cheapest audit: most failed launches die within hours. "
            "Full points at >=72h, near zero inside the first hour."
        ),
        sources=_sources(c, "pool_created_at"),
    )


def rule_buy_sell_balance(c: TokenCandidate) -> RuleResult:
    max_points = 10.0
    buys, sells = _num(c, "buys_h24"), _num(c, "sells_h24")
    if buys is None or sells is None or (int(buys) + int(sells)) == 0:
        return _missing("buy_sell_balance", "Buy/sell balance (24h)", max_points, "transaction counts")
    share = int(buys) / (int(buys) + int(sells))
    if 0.45 <= share <= 0.65:
        points = max_points
    elif share < 0.45:
        points = _linear(share, good=0.45, bad=0.25, max_points=max_points)
    else:
        points = _linear(share, good=0.65, bad=0.85, max_points=max_points)
    return RuleResult(
        rule_id="buy_sell_balance",
        title="Buy/sell balance (24h)",
        points=points,
        max_points=max_points,
        observed=f"{int(buys)} buys vs {int(sells)} sells ({share * 100:.0f}% buys)",
        explanation=(
            "Balanced flow (45-65% buys) scores full points. Sell-dominated flow "
            "signals distribution; one-sided buy frenzies signal promotion, not demand."
        ),
        sources=_sources(c, "buys_h24", "sells_h24"),
    )


def rule_price_stability(c: TokenCandidate) -> RuleResult:
    max_points = 10.0
    drawdown = _num(c, "max_drawdown_24h_pct")
    if drawdown is None:
        return _missing("price_stability", "Price stability (24h OHLCV)", max_points, "OHLCV data")
    points = _linear(drawdown, good=20.0, bad=70.0, max_points=max_points)
    return RuleResult(
        rule_id="price_stability",
        title="Price stability (24h OHLCV)",
        points=points,
        max_points=max_points,
        observed=f"price is {drawdown:.1f}% below its 24h peak",
        explanation=(
            "A large fall from the peak means demand or liquidity is already leaving. "
            "Full points at <=20% drawdown, zero at >=70%."
        ),
        sources=_sources(c, "max_drawdown_24h_pct"),
    )


RULES = (
    rule_holder_concentration,
    rule_liquidity_depth,
    rule_liquidity_vs_valuation,
    rule_turnover,
    rule_pool_age,
    rule_buy_sell_balance,
    rule_price_stability,
)


def score_candidate(candidate: TokenCandidate, now: dt.datetime | None = None) -> ScoreResult:
    results: list[RuleResult] = []
    for rule in RULES:
        if rule is rule_pool_age:
            results.append(rule(candidate, now))
        else:
            results.append(rule(candidate))
    total = round(sum(r.points for r in results), 2)

    hard_flags: list[str] = []
    top1 = _num(candidate, "top1_pct")
    if top1 is not None and top1 >= TOP1_AVOID_PCT:
        hard_flags.append(
            f"Single wallet holds {top1:.1f}% of supply (>= {TOP1_AVOID_PCT:.0f}%): "
            "one actor can end this market at will."
        )
    reserve = _num(candidate, "reserve_usd")
    if reserve is not None and reserve < MIN_VIABLE_RESERVE_USD:
        hard_flags.append(
            f"Pool reserve {_fmt_usd_exact(reserve)} is below the "
            f"${MIN_VIABLE_RESERVE_USD:,.0f} viability floor: there is no realistic exit."
        )

    if hard_flags or total < WATCH_MIN:
        verdict = VERDICT_AVOID
    elif total >= PROMISING_MIN:
        verdict = VERDICT_PROMISING
    else:
        verdict = VERDICT_WATCH
    return ScoreResult(total=total, verdict=verdict, rules=results, hard_flags=hard_flags)
