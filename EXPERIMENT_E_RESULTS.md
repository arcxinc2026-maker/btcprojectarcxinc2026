# Experiment E — results

**US session directional forecasting. 2026-12-04.**
Specification frozen and committed at `a04ac16` before this ran.

Research venue: Binance BTCUSDT. Execution modelled on Binance spot 1-minute
opens. **Not validated Hyperliquid profitability.**

---

## Verdict

| | Verdict |
|---|---|
| **Primary hypothesis** — 08:00 ET information predicts 08:00→16:00 direction | **NO-GO** |
| **Secondary hypothesis** — noon reassessment improves on holding the bias | **NO-GO** |

| Model | Weekday | Weekend |
|---|---|---|
| M0 unconditional | INCONCLUSIVE (no trades by construction) | INCONCLUSIVE |
| M1 momentum | NO-GO | INCONCLUSIVE (insufficient data) |
| M2 mean reversion | NO-GO | INCONCLUSIVE |
| M3 OHLCV + structure | NO-GO | INCONCLUSIVE |
| M4 + derivatives | NO-GO | INCONCLUSIVE |
| M5 + CVD | NO-GO | INCONCLUSIVE |

## Sample

2,130 sessions built, **2,129 complete**, of which **1,520 weekday** and 609
weekend. After walk-forward (15 folds, 18/6/3 months), **977 weekday sessions**
were evaluated out-of-sample per model.

Weekends are reported separately and are INCONCLUSIVE: with roughly 156
weekend sessions in an 18-month training window, no fold met the minimum
fitting sample, so no weekend model was produced. This is insufficient
evidence, not evidence of absence.

## Directional class distribution (weekday, 08:00 → 16:00)

| Class | Share |
|---|---|
| NEUTRAL | 39.6% |
| DOWN | 31.6% |
| UP | 28.8% |

The US session is flat by the specified band on nearly 40% of weekdays, and
very slightly more often down than up. A persistent intraday drift is not
visible here.

## Primary hypothesis: forecast skill

**Three-class Brier skill against the training-derived unconditional
baseline, 977 out-of-sample weekday sessions. Requirement ≥ +0.05.**

| Model | Brier | Baseline Brier | Skill |
|---|---|---|---|
| M0 unconditional | 0.6695 | 0.6695 | +0.0000 |
| M1 momentum | 0.6947 | 0.6695 | **−0.0377** |
| M2 mean reversion | 0.6815 | 0.6695 | **−0.0180** |
| M3 OHLCV + structure | 0.6868 | 0.6695 | **−0.0259** |
| M4 + derivatives | 0.6893 | 0.6695 | **−0.0297** |
| M5 + CVD | 0.6909 | 0.6695 | **−0.0321** |

Every fitted model is **worse than predicting the training base rate**. Not
merely short of the +0.05 bar — negative. On 977 sessions this is an adequate
sample, so the primary hypothesis is rejected rather than left open.

Adding features made it worse, monotonically from M2 through M5. That is the
signature of a model fitting noise in the training window and carrying it
into the test window, which is what should happen when the features carry no
signal.

## Economic results

The 60% / 20pp entry gate admitted **1.8% to 3.9%** of sessions:

| Model | Trades | Gate rate | Net PF | Net expectancy | Profitable folds |
|---|---|---|---|---|---|
| M1 momentum | 38 | 3.9% | 0.704 | −18.27 bps | 7% |
| M2 mean reversion | 18 | 1.8% | 1.379 | +36.94 bps | 33% |
| M3 OHLCV + structure | 24 | 2.5% | 1.241 | +17.94 bps | 27% |
| M4 + derivatives | 28 | 2.9% | 1.063 | +4.84 bps | 27% |
| M5 + CVD | 25 | 2.6% | 0.793 | −19.95 bps | 27% |

All are far below the 300-trade minimum and the 75% fold requirement.
**M2's profit factor of 1.379 and +36.94 bps come from 18 trades and are
noise.** They are reported because the specification requires reporting, not
because they mean anything. The same applies to the long/short splits below.

### Long versus short (Policy A)

| Model | Long n | Long bps | Short n | Short bps |
|---|---|---|---|---|
| M1 | 23 | −21.3 | 15 | −13.6 |
| M2 | 17 | +36.9 | 1 | +37.0 |
| M3 | 12 | +76.6 | 12 | −40.8 |
| M4 | 18 | +16.3 | 10 | −15.8 |
| M5 | 14 | +32.4 | 11 | −86.6 |

The long/short asymmetry is large and in the direction one would expect from
an asset that rose over the sample, but every cell is 1–23 trades. No weight
should be placed on any of it.

## Secondary hypothesis: does the noon revision help?

Paired daily differences, Policy B minus Policy A, on matched sessions.
Requirement: positive lower bound of a 95% block-bootstrap CI.

| Model | A | B | B − A | 95% CI | Revision helps? |
|---|---|---|---|---|---|
| M1 | −18.27 | −4.12 | +14.15 | [−16.5, +44.3] | No — crosses zero |
| M2 | +36.94 | +62.01 | +25.07 | not estimable (n=18) | No |
| M3 | +17.94 | −2.60 | **−20.54** | **[−72.3, −3.8]** | **No — significantly worse** |
| M4 | +4.84 | +24.59 | +19.75 | [−37.6, +99.1] | No — crosses zero |
| M5 | −19.95 | −5.42 | +14.53 | [−28.3, +33.8] | No — crosses zero |

**No model shows the required positive lower bound.** The only statistically
distinguishable result is M3, where the revision made things significantly
*worse* — the paired interval sits entirely below zero.

### What the revision actually did

| Model | flat | hold | reverse |
|---|---|---|---|
| M1 | 35 | 3 | 0 |
| M2 | 12 | 5 | 1 |
| M3 | 20 | 4 | 0 |
| M4 | 24 | 3 | 1 |
| M5 | 21 | 4 | 0 |

Only **two reversals occurred in the entire experiment**. The noon gate
almost never re-qualifies the original direction either, so Policy B in
practice means "exit at noon" on roughly 85% of sessions. The secondary
hypothesis as specified was therefore barely testable: it reduced to a
half-session exit rule rather than a genuine reassessment, and even that did
not help.

This is worth stating plainly for the record: the 60%/20pp gate applied at
noon is strict enough that "revise the bias" and "close early" became nearly
the same policy.

## Cost sensitivity (diagnostic)

Reported at 0 / 13 / 19 / 25 / 40 bps as instructed; qualification judged at
25 and 40 only. With 18–38 trades per model these figures carry no weight,
and the relevant cost conclusion remains the one from Experiment A: gross
edge is too thin for the cost level to be the deciding factor.

## Macro data

Nasdaq futures, DXY and Treasury yields were **not included**. No free,
correctly timestamped source was verified, and the specification directed
that the core experiment not be delayed for unavailable macro data. This is
recorded as a genuine gap, not a negative finding.

## Configurations evaluated

Six models × two populations = 12 evaluations, plus two forecast times
(08:00 and 12:00) per model. No hyperparameter search was performed. No
parameter was changed in response to any result.

## Conclusion

The daily-bias hypothesis does not survive. Information available at 08:00
Eastern produced **negative** Brier skill against the training base rate on
977 out-of-sample weekday sessions, across momentum, mean-reversion,
structural, derivatives-positioning and CVD feature sets. Adding features
made forecasts monotonically worse.

The noon revision policy did not independently improve net expectancy in any
model, and in the one case where the paired interval excluded zero it was
harmful.

**Final: NO-GO on both hypotheses.**

Per the research boundary, no further experiment begins. Volatility
forecasting and first-touch barrier forecasting remain unauthorized and
untouched.

## Limitations

- Single venue (Binance), single architecture (L2 multinomial logistic
  regression), as specified.
- Weekend population is genuinely untested, not refuted.
- No macro features.
- Session windows for Asia and Europe are conventional approximations
  defined in ET; a different convention could shift those two features.
- The 2026 holdout remains burned; these are development evidence only.
