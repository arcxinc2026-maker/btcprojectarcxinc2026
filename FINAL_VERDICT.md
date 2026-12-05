# Final verdict — NO-GO

**2026-12-04. Project concluded.**

No feature set qualified at any horizon. Per the agreed decision rule, this is
a final NO-GO and the research concludes here.

Research venue: Binance BTCUSDT (spot + USD-M futures). Execution modelled on
Binance spot 1-minute opens. **These are not validated Hyperliquid results.**

---

## Verdict table

| Feature set | 1h | 4h | 24h |
|---|---|---|---|
| A0 — OHLCV + structure | NO-GO | NO-GO | NO-GO |
| B — A0 + OI + funding | NO-GO | NO-GO | NO-GO |
| D1 — A0 + spot/futures CVD | NO-GO | NO-GO | NO-GO |
| D2 — A0 + OI + funding + CVD | NO-GO | NO-GO | NO-GO |

Experiment C (liquidations) is **inconclusive and was not run**: the Binance
archive publishes no liquidation history at any granularity, and the only
free alternative requires a Coinalyze key that was never configured. Per the
ruling, we proceeded without it rather than purchasing data.

## Why NO-GO rather than INCONCLUSIVE

The trade counts are far below the minimums — but that shortfall is a
*symptom*, not the reason for the verdict. The decisive evidence is
statistical and rests on a large sample.

**Three-class Brier skill, ~32,000 out-of-sample observations per cell.
Requirement: ≥ +0.05.**

| Feature set | 1h | 4h | 24h |
|---|---|---|---|
| A0 | +0.0297 | +0.0106 | −0.0050 |
| B | +0.0284 | +0.0102 | −0.0093 |
| D1 | +0.0235 | +0.0085 | −0.0050 |
| D2 | +0.0255 | +0.0089 | −0.0058 |

Every cell fails, and at 24h all four are **negative** — the calibrated model
is worse than forecasting the unconditional base rate. The best result
anywhere is +0.030 against a +0.05 bar, on 32,465 observations. This is not
an insufficient-evidence result; it is adequate evidence of no skill.

## CVD added nothing

Requirement: ≥3% relative out-of-sample Brier reduction versus the matched
model without CVD.

| Horizon | Comparison | Brier before → after | Change | Result |
|---|---|---|---|---|
| 4h | D1 vs A0 | 0.64088 → 0.64223 | **−0.21%** | FAIL |
| 4h | D2 vs B | 0.64112 → 0.64198 | **−0.13%** | FAIL |
| 24h | D1 vs A0 | 0.66173 → 0.66174 | −0.00% | FAIL |
| 24h | D2 vs B | 0.66453 → 0.66223 | +0.35% | FAIL |
| 1h | D1 vs A0 | 0.54449 → 0.54802 | **−0.65%** | FAIL |
| 1h | D2 vs B | 0.54504 → 0.54668 | **−0.30%** | FAIL |

Five of six comparisons got *worse* when CVD was added; the sixth improved by
0.35% against a 3% bar. The incremental profit-factor and expectancy
requirements are therefore not reached either.

This is the clearest result in the project. Historical spot and futures CVD,
over 1h / 4h / 24h windows, normalized by traded volume, carries **no
incremental predictive value** for BTC direction at these horizons. It was
the single most promising hypothesis and it did not survive contact with
out-of-sample data.

## The entry gate almost never fires

The 60% probability / 20-percentage-point separation gate admitted between
**0.02% and 0.28%** of observations:

| Feature set | 1h | 4h | 24h |
|---|---|---|---|
| A0 | 14 trades (0.04%) | 5 (0.02%) | 20 (0.06%) |
| B | 92 (0.28%) | 5 (0.02%) | 40 (0.12%) |
| D1 | 15 (0.05%) | 16 (0.05%) | 25 (0.08%) |
| D2 | 52 (0.16%) | 13 (0.04%) | 25 (0.08%) |

A properly calibrated model on this data is almost never confident, which is
the correct behaviour for an unpredictable target. The gate is working; there
is simply nothing for it to find. Trade counts of 5–92 against minimums of
150–500 mean no economic metric from this experiment carries weight, and
figures such as D1's 24h profit factor of 2.542 on **25 trades** are noise
and must not be read as a result.

## Cost sensitivity (diagnostic)

Reported at 0 / 13 / 19 / 25 / 40 bps as instructed. Qualification was judged
only at 25 and 40. Because trade counts are so small, these figures are not
load-bearing, and the Experiment A cost picture is the informative one: even
at **zero cost**, gross profit factors across all strategies ranged ~1.00–1.23
with directional accuracy of 46–53%. The venue fee floor of ~19 bps does not
rescue anything: the gross edge is too thin to matter at any cost level.

## Harness audit

Eight checks requested; four defects found and fixed, with 15 regression
tests added. Full detail in `HARNESS_AUDIT.md`. Summary:

| Check | Result |
|---|---|
| Three-class Brier on calibrated probabilities | Was absent; now implemented |
| Binary Brier not oversold as calibration | Satisfied |
| Timestamps crossing fold boundaries | **Defect** — exits could run ~1h past window end; fixed |
| Bootstrap block consistency | **Defect** — blocks were trade counts, not elapsed time; fixed |
| Empty folds disclosed | **Defect** — silently skipped, inflating fold rates; fixed |
| Buy-and-hold vs repeated always-long | **Defect** — no true passive benchmark; added |
| Matched-timestamp baselines | **Defect** — compared across different timestamp sets; fixed |
| Feature availability timestamps | Satisfied for A; as-of joins added for OI and funding |

None of the defects created a false positive. Two of them made the baselines
look worse than reality, which if anything flattered the strategies.

## Burned holdout

Jan–Nov 2026 is burned and reclassified as in-sample
(`BACKTEST_SPEC.md` §1.7). Affected folds identified explicitly:

| Fold | Test window | Status |
|---|---|---|
| 0–10 | 2023-01-01 → 2025-10-01 | clean |
| 11 | 2025-10-01 → 2026-01-01 | partial |
| 12–15 | 2026-01-01 onward | burned |

All results above are development evidence only. Since nothing qualified, no
prospective paper test is triggered.

## Data actually used

| Dataset | Rows | Period | Completeness |
|---|---|---|---|
| Spot 1h | 51,106 | 2021-01-01 → 2026-10-31 | 99.973% (7 gaps) |
| Futures 1h | 51,120 | same | 100% |
| Spot 1m (execution) | 3,066,127 | same | 7 gaps, 1,073 missing |
| Open interest (5m) | 612,839 | same | 99.902% (152 gaps) |
| Funding (8h) | 6,390 | same | complete |

All gaps left as gaps. No interpolation anywhere.

## Limitations of this conclusion

Stated so the verdict is not over-read:

- **One venue.** Binance. Hyperliquid order flow may behave differently; this
  was not tested and the result should not be transferred to it.
- **One architecture.** L2 multinomial logistic regression, as instructed. A
  linear model cannot capture interactions, and no claim is made that *no*
  model could find structure here. What is shown is that this specification's
  features carry little linearly extractable directional information.
- **Candle-resolution CVD**, not tick CVD. Tick `aggTrades` exist and were not
  used. If CVD has value, it may live at a resolution this study did not
  examine — though a 0.3% Brier change is a long way from the 3% bar.
- **Hourly minimum window.** The specified 15m CVD window was unavailable from
  hourly bars and was not substituted.
- **No liquidations.** Experiment C is untested, not refuted.

## Conclusion

Across four feature sets, three horizons, 15 walk-forward folds and ~32,000
out-of-sample observations per cell, no configuration reached the required
Brier skill, and CVD — the most promising untested input — produced no
incremental value.

**Final verdict: NO-GO. The project concludes.** No paid hosting,
notifications, dashboards or further infrastructure were built, and none are
warranted. The objective was to determine whether building a trading system
is justified. On this evidence, it is not.
