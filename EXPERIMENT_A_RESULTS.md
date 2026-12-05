# Experiment A — baseline results

**OHLCV and derived structure only. 2026-12-04.**

Research venue: Binance BTCUSDT spot. Execution: Binance BTCUSDT spot 1-minute
opens. **These are not validated Hyperliquid results**, and funding is
reported only as a perpetual overlay.

---

## Verdict

| Horizon | Verdict | Qualifying strategies |
|---|---|---|
| 1h | **NO-GO** | none |
| 4h | **NO-GO** | none |
| 24h | **NO-GO** | none |

No strategy family, and no combination of them, produced a positive net
expectancy at either cost scenario on walk-forward out-of-sample data. This
is a negative result and is reported as one.

## Setup

- Period 2021-01-01 → 2026-10-31, 51,106 spot 1h bars, 3,066,127 1m bars.
- 15 walk-forward folds (18-month train / 6-month calibration / 3-month test),
  evaluated on **test windows only**.
- 24h embargo at each window start; observations whose outcome window crossed
  a window end were purged.
- Entry at the first 1m open ≥60s after the signal bar closed; exit at the
  horizon. No overlapping positions per horizon.
- 25 bps round-trip costs (normal) and 40 bps (stressed).
- **16 declared configurations × 3 horizons = 48 evaluations.** No parameter
  was fitted; every configuration was declared in code before results were
  seen, with one disclosed exception (below).

## The finding, in one line

**Directional accuracy sits at 46–53% — a coin flip — and gross edge is too
small to clear 25 bps of cost.**

Best performers by gross profit factor, with net results beside them:

### 1h — minimum 500 trades

| Strategy | n | gross PF | dir. acc. | net PF | net bps | profitable folds |
|---|---|---|---|---|---|---|
| volatility/expansion24_1.2 | 843 | 1.121 | 0.463 | 0.379 | −22.55 | 0% |
| baseline_always_long | 32,478 | 1.033 | 0.506 | 0.226 | −24.50 | 0% |
| session/us_morning_long | 5,415 | 1.026 | 0.508 | 0.328 | −24.46 | 0% |
| momentum/roc24_2pct | 9,736 | 1.015 | 0.488 | 0.305 | −24.70 | 0% |
| trend/sma24 | 32,478 | 1.014 | 0.484 | 0.231 | −24.79 | 0% |

Net expectancy clusters at roughly **−25 bps**, which is the cost itself. Gross
edge is approximately zero at this horizon.

### 4h — minimum 300 trades

| Strategy | n | gross PF | dir. acc. | net PF | net bps | profitable folds |
|---|---|---|---|---|---|---|
| ict/sweep_displacement | 72 | 1.360 | 0.528 | 0.788 | −11.01 | 60% |
| volatility/expansion24_1.2 | 568 | 1.188 | 0.495 | 0.629 | −18.36 | 7% |
| volatility/expansion96_1.5 | 186 | 1.120 | 0.468 | 0.672 | −19.59 | 33% |
| continuation/breakout96 | 679 | 1.114 | 0.474 | 0.596 | −20.82 | 7% |
| baseline_always_long | 8,109 | 1.079 | 0.509 | 0.497 | −22.61 | 0% |

### 24h — minimum 150 trades

| Strategy | n | gross PF | dir. acc. | net PF | net bps | profitable folds |
|---|---|---|---|---|---|---|
| continuation/breakout96 | 398 | 1.231 | 0.495 | 0.954 | −4.69 | 40% |
| session/asia_long | 1,339 | 1.181 | 0.513 | 0.879 | −10.97 | 40% |
| baseline_always_long | 1,339 | 1.181 | 0.513 | 0.879 | −10.97 | 40% |
| volatility/expansion96_1.5 | 123 | 1.176 | 0.496 | 0.956 | −5.46 | 40% |
| momentum/roc24_2pct | 783 | 1.114 | 0.469 | 0.860 | −14.63 | 33% |

## What this says

1. **Costs are the binding constraint, not signal quality.** Net expectancy at
   1h is almost exactly minus the cost for every strategy and every baseline.
   Nothing generates enough gross edge to pay 25 bps.
2. **Nothing beats buy-and-hold.** `baseline_always_long` ranks near the top of
   gross profit factor at every horizon. At 24h it is indistinguishable from
   the best "strategy" (`session/asia_long` produces identical numbers, because
   over this sample a long-only session filter and always-long select nearly
   the same trades). Any apparent edge is BTC's uptrend, not timing.
3. **Longer horizons are less bad, and the reason is arithmetic.** Gross PF
   rises from ~1.03 at 1h to ~1.18 at 24h, and net expectancy improves from
   −25 bps to −5 bps, because a fixed 25 bps cost is amortized over a larger
   move. That is cost amortization, not predictive skill: directional accuracy
   does not improve with horizon (0.506 → 0.509 → 0.513 for always-long).
4. **ICT is not special, and is also not refuted here.** `sweep_displacement`
   had the highest gross PF at 4h (1.360) and the best net result of any
   non-trivial rule, but produced only **72 trades** against a 300-trade
   minimum. It is INCONCLUSIVE on sample size, not NO-GO on performance. It is
   the one rule in this experiment worth re-testing with a looser definition
   to raise sample count — a change that must be declared before running.
5. **No fold stability.** Profitable-fold rates run 0–60% against a 75%
   requirement. Even the better gross performers fail across time.
6. **Brier skill is strongly negative** (−0.76 to −4.53) for every rule. This
   is expected and not very informative: discrete ±1 signals were scored as
   0/1 probabilities, which is the worst case for a Brier score. It confirms
   these outputs are **not** probabilities and must not be presented as such.
   A meaningful calibration test needs a probabilistic model, which Experiment
   A does not contain.

## Disclosed deviation

`combined/equal_vote` at threshold 0.5 fired **once in six years** — agreement
among fourteen heterogeneous rules is almost never that strong, so the
configuration was degenerate and untestable. A second threshold (0.2) was
added **after** observing that, and evaluated as an additional declared
configuration. This was a fix to a non-functional test, not a response to
disappointing returns; both thresholds are reported, and both are counted in
the 16 configurations. At 0.2 the combined model produced 4,897 / 2,454 / 928
trades and was NO-GO at every horizon.

The single-trade 0.5 results showing `PF=inf` and `+99.83 bps` are an artifact
of n=1 and carry no information.

## Harness corrections made during the run

Both were found by running the code, and both are conformance or correctness
fixes rather than performance changes:

1. **Horizon-scoped ATR.** The neutral band was using base-interval ATR(14)
   instead of horizon-period ATR(14). Fixed; the band now binds as the spec
   intends (at 24h it never sits at the 25 bp floor, where previously it did
   96% of the time at 1h).
2. **Block bootstrap guard.** With fewer than three blocks the resamples are
   near-copies of the whole series and the interval became meaningless — in
   one case the reported lower bound sat *above* the sample mean. Such cases
   now return NaN and fail the CI criterion explicitly rather than producing
   a flattering number.

## Limitations

- Spot execution. A perpetual-executed version would add funding; the overlay
  is computed per trade and does not change any verdict.
- Discrete signals, so calibration is not meaningfully testable here.
- Fixed-time exits only. The ATR stop/target secondary experiment
  (spec amendment §1.4) has not been run.
- Binance venue. Whether these rules behave differently on Hyperliquid is
  untested and is not assumed either way.
- 7 gaps and 14 missing bars in the spot 1h series; left as gaps.

## What would change the answer

Not parameter tuning. The gap is roughly 25 bps per trade of missing gross
edge, which is large. The candidates that could plausibly close it:

- **Lower cost assumptions**, if 25 bps round trip is pessimistic for the
  actual execution venue. This is worth checking, because at 24h the gap is
  only ~5 bps and a materially lower cost assumption flips the sign.
- **Experiment B/C/D features** — open interest, funding, and especially CVD —
  which Experiment A deliberately excludes.
- **Selective trading** rather than always-on signals: the rules here fire
  constantly, and the two highest gross-PF rules were the two most selective.
