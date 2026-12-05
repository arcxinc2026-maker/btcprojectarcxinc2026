# EXPERIMENT_E_SPEC.md — US session directional forecasting

**Frozen and committed before the experiment is run, 2026-12-04.**

This reopens the project for one previously specified but unreported
question. The NO-GO verdict on the rolling 1h / 4h / 24h experiments stands
and is not revisited.

The question is whether establishing and revising a daily trading bias has
measurable value — not whether another attractive-looking historical
strategy can be found.

---

## 1. Hypotheses

**Primary.** Market conditions observable at 08:00 America/New_York contain
predictive information about BTC direction from 08:00 to 16:00 the same day.

**Secondary.** Reassessing that bias at 12:00 improves predictive accuracy
and economic performance relative to holding the morning bias to 16:00.

## 2. Session definitions

All boundaries are defined in **America/New_York** and converted to UTC per
date, so daylight-saving transitions are handled by the timezone database
rather than a fixed offset.

| Session | Window (ET) |
|---|---|
| US session (forecast target) | 08:00 → 16:00 same day |
| Afternoon sub-session | 12:00 → 16:00 same day |
| Overnight (feature window) | 16:00 previous session → 08:00 |
| Asian (feature window) | 20:00 previous day → 02:00 |
| European (feature window) | 02:00 → 08:00 |

A session is included only if the underlying 1h bars covering 08:00–16:00
are present. Sessions on days with missing bars across the window are
excluded and counted.

**Weekdays (Mon–Fri ET) are the primary evaluation population.** Weekends are
evaluated separately and reported separately; they are never pooled into the
primary result. Crypto trades on US market holidays, so holidays are retained
in the weekday population and flagged, not dropped — dropping them would
discard real sessions on a calendar that does not govern this market.

## 3. Outcome definition

For a forecast made at time T (08:00 or 12:00) with forecast price P(T) and
session close price P(16:00):

```
r = P(16:00) / P(T) - 1

band = max( 0.0025 , 0.25 x ATR14_session / P(T) )
```

`ATR14_session` is ATR(14) computed on **previous completed 8-hour US session
candles** (08:00–16:00 ET), using only sessions that closed strictly before
the forecast date. The ATR series is lagged one session before use.

```
r >  +band  -> UP
r <  -band  -> DOWN
else        -> NEUTRAL
```

The same band applies to the noon forecast, computed from the same session
ATR but against P(12:00).

## 4. Features

All features use only information timestamped at or before the forecast
moment. Open interest and funding are joined as-of, backwards, as in
`model.py`.

**Overnight and prior-session returns**
- Asian session return, European session return, full overnight return
- Previous US session return and its direction
- Previous-day momentum (2- and 5-session returns)

**Range and volatility**
- Overnight high–low range, normalized by price
- Overnight range relative to its 20-session median (compression/expansion)
- Session ATR(14), normalized by price
- Overnight realized volatility from hourly returns

**Order flow**
- Overnight spot CVD and futures CVD, each normalized by volume in the window
- Spot-minus-futures CVD divergence over the overnight window
- Overnight taker buy ratio, spot and futures

**Derivatives positioning**
- Open interest change over the overnight window, and over 24h
- Open interest z-score against a 7-day window
- Funding rate at 08:00, and its percentile over a trailing 90-day window

**Price location**
- Price relative to the current daily open (00:00 UTC)
- Price relative to previous day's high and low
- Distance from overnight VWAP
- Position within the overnight range (0 = low, 1 = high)

**Structure**
- Overnight sweep of the previous session's high or low
- Overnight break of structure up or down

**Volume**
- Overnight volume relative to its 20-session median

**Macro** (Nasdaq futures, DXY, Treasury yields) is included **only** if a
free, correctly timestamped source is available without delaying the core
experiment. If unavailable it is reported as unavailable and omitted — never
approximated.

## 5. Models

Architecture is fixed: the existing **L2-regularized multinomial logistic
regression** (C = 1.0, lbfgs, isotonic calibration fitted on the calibration
window). No hyperparameter search.

Six comparisons, identical timestamps throughout:

| Id | Features |
|---|---|
| M0 | Unconditional session-direction probabilities (training base rates) |
| M1 | Overnight momentum continuation only |
| M2 | Overnight mean reversion only |
| M3 | OHLCV and session structure |
| M4 | M3 + derivatives positioning (OI, funding) |
| M5 | M4 + overnight spot and futures CVD |

M0 is a fixed baseline, not a fitted model: it emits the training window's
class frequencies for every observation.

## 6. Forecast schedule

- 08:00 ET — forecast UP / DOWN / NEUTRAL for 08:00 → 16:00.
- 12:00 ET — separate forecast for 12:00 → 16:00, using information
  available at noon.

Both are evaluated as forecasts in their own right, independently of trading.

## 7. Bias revision policies

**Policy A.** Take the morning bias at 08:00 and hold to 16:00.

**Policy B.** Take the morning bias at 08:00, and permit one reassessment at
12:00:
- Reverse only when the opposing direction's probability reaches **60%** and
  exceeds the original direction's updated probability by at least
  **20 percentage points**.
- Move to flat when neither direction qualifies under the standard entry gate.
- Otherwise hold.

**Cost accounting.** Costs are charged per side at half the round-trip rate:

| Case | Sides | Cost at 25 bps round trip |
|---|---|---|
| Policy A, or B with no change | 2 | 25 bps |
| B, exit to flat at noon | 2 | 25 bps |
| B, reversal at noon | 4 | 50 bps |

A reversal therefore has to overcome double the cost, which is the point of
testing it rather than assuming it helps.

## 8. Execution

Unchanged from the established assumptions:

- Entry at the first 1-minute open at least **60 seconds** after the forecast
  timestamp.
- Exit at the first 1-minute open at or after 16:00 ET.
- 25 bps round-trip normal, 40 bps stressed; diagnostic grid at
  0 / 13 / 19 / 25 / 40.
- Historical funding applied as a perpetual overlay, reported separately.
- No leverage. No overlapping positions — one session, one position.

Forecast accuracy is evaluated separately from trade profitability
throughout.

## 9. Evaluation

The existing chronological walk-forward framework: 18-month train,
6-month calibration, 3-month test, rolling by 3 months. Scaling, fitting and
calibration use train and calibration windows only.

Block bootstrap for confidence intervals, with blocks defined in elapsed
time (7 days) and a minimum of three blocks.

## 10. Acceptance criteria

All must hold:

- Minimum **300** out-of-sample executed trades.
- Brier skill ≥ **5%** against the **training-derived** unconditional session
  baseline (not the test-derived base rate).
- Net profit factor ≥ **1.30** at 25 bps.
- Net profit factor ≥ **1.10** at 40 bps.
- Positive lower bound of a 95% block-bootstrap CI on net expectancy.
- At least **75%** profitable walk-forward folds, computed over all folds.

The revision policy is judged separately and must **independently** improve
net expectancy over Policy A, with a positive lower 95% confidence bound on
the **paired daily return differences** (B − A on matched sessions).

## 11. Standing constraints

- The 2026 holdout remains burned. All results are development evidence.
- Any qualifying model requires prospective validation before anything else.
- No parameter is adjusted in response to disappointing results.
- The number of configurations evaluated is reported.
- If Experiment E fails, no further experiment begins automatically.
  Volatility forecasting and first-touch barrier forecasting are noted as
  possible future objectives and are **not** authorized.
- No paid hosting, subscriptions, notifications or dashboards.
