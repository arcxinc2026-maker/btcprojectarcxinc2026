# BACKTEST_SPEC.md — frozen research specification

**Status: FROZEN as of 2026-12-04.**

This document is fixed before any holdout evaluation. Changing anything below
after seeing holdout results invalidates the holdout. Amendments are appended
with a date and a reason, never applied silently, and any amendment made after
holdout exposure retires that holdout permanently.

The objective is not to produce a trading system. It is to determine whether
building one is justified.

---

## 1. Outcome definition

For each forecast horizon H ∈ {1h, 4h, 24h}, the realized outcome of a
forecast made at time t is classified from the return r = (P(t+H) − P(t)) / P(t),
where P is the close of the reference series.

**Neutral band.** The band for horizon H is

```
band_H = max( 0.0025 , 0.25 × ATR14_H / P(t) )
```

where `ATR14_H` is the 14-period Average True Range computed on H-period
candles, using only candles closed at or before t.

```
r >  +band_H  -> UP
r <  −band_H  -> DOWN
otherwise     -> NEUTRAL
```

Both components are required: the 25 bp floor prevents the band collapsing in
quiet regimes, and the ATR term prevents it being meaninglessly narrow in
volatile ones. The band is recomputed per observation, never fitted.

## 2. Data windows

| Window | Length | Purpose |
|---|---|---|
| Training | 18 months | Rule and parameter selection |
| Calibration | 6 months | Probability calibration only |
| Walk-forward test | 3 months | Out-of-sample evaluation |
| Final holdout | Jan–Nov 2026 | Touched exactly once, at the end |

Walk-forward is strictly chronological and rolls forward in 3-month steps. No
observation from a later window may inform an earlier one. The final holdout
is valid **only if genuinely untouched** — if any holdout data is inspected
during development, the holdout is declared burned and reported as such rather
than quietly reused.

## 3. Execution assumptions

- **Entry price:** the open of the next available 1-minute candle beginning at
  least **60 seconds** after the signal timestamp. No same-bar fills.
- **Transaction costs:** 25 bps round trip (normal), 40 bps round trip
  (stressed). Both are reported for every result; neither is optimized.
- **Funding:** applied for the holding period at the venue's actual historical
  rate, on the venue's own schedule, with the period convention preserved.
- **Leverage:** none during initial evaluation.
- **Overlap:** no overlapping positions within a horizon. A signal arriving
  while a position of the same horizon is open is recorded as skipped, and the
  skip count is reported.
- **Slippage** beyond the spread assumption above is not modeled; this is a
  stated limitation, not an omission.

## 4. Exits

- **Primary experiment:** fixed time exit at exactly H after entry.
- **Secondary experiment:** ATR-based stop and target, specified before
  running and reported separately. Results from the two are never blended.

## 5. Look-ahead controls

- Every feature at time t uses only candles **closed** at or before t.
- Indicators with warm-up periods emit nothing until fully warmed.
- The candle containing t is excluded from feature computation.
- Resampling to higher timeframes is right-closed and right-labelled, so a
  4h bar is available only after it has closed.
- Any feature that cannot satisfy this is dropped rather than approximated.

## 6. Controlled experiments

Identical evaluation periods across all four, so differences are attributable
to the feature set rather than the sample.

| | Feature set |
|---|---|
| **A** | OHLCV and derived structure |
| **B** | A + open interest + funding |
| **C** | B + historical liquidations, where complete data exists |
| **D** | Strongest qualifying set + historical spot and futures CVD |

Experiment C runs only over periods with verified complete liquidation
coverage; periods without it are excluded from C and the exclusion is
reported. Missing liquidation data disables liquidation-dependent rules
rather than substituting a proxy. Volume spikes are never used as a stand-in
for liquidations.

## 7. Strategy families

Evaluated on equal terms, with no prior weighting. ICT receives no privileged
status.

1. ICT liquidity and structure
2. Trend continuation
3. Momentum
4. VWAP and mean reversion
5. Volatility expansion
6. Open interest divergence
7. Funding extremes
8. Liquidation exhaustion
9. Session-specific statistical behavior

## 8. Evidence thresholds

A strategy qualifies only on meeting **all** of the following.

**Minimum out-of-sample trade counts**

| Horizon | Minimum trades |
|---|---|
| 1h | 500 |
| 4h | 300 |
| 24h | 150 |

**Performance**

- Net profit factor ≥ **1.30** at 25 bps round-trip costs
- Net profit factor ≥ **1.10** at 40 bps round-trip costs
- Positive net expectancy after costs and funding
- Positive **lower bound** of a 95% block-bootstrap confidence interval on
  mean trade return (block length ≥ the horizon, ≥ 1000 resamples)

Falling short on any single criterion is a negative result and is reported as
one.

## 9. Probability calibration

- No probability is published before calibration and independent validation.
- Until then all model outputs are labelled **"experimental directional
  scores"** and are never presented as chances of success.
- Calibration is measured with Brier score, log loss and calibration curves,
  always against naive baselines: unconditional base rate, persistence, and
  always-NEUTRAL.
- A model that fails to beat the naive baselines is reported as having failed,
  not re-tuned until it passes.

## 10. Daily bias study

A separate question, same discipline.

- Does a forecast generated at **08:00 America/New_York** predict direction
  through **16:00** the same day?
- Does revising the bias intraday on new information beat holding the morning
  bias unchanged?
- The comparison is against holding the morning bias, not against a null
  forecast, so revision must earn its keep.
- Timestamps are stored UTC and converted for session boundaries, with US
  daylight-saving transitions handled explicitly.

## 11. Research conduct

- Negative findings are reported in full and are the expected outcome.
- Parameters are not adjusted after seeing results to manufacture profit. Any
  variant tried is counted and reported, so the reader can judge the
  multiple-comparisons burden.
- The number of distinct strategy configurations evaluated is reported
  alongside results, since a profitable result found after 200 attempts is
  not the same as one found after 3.
- A strategy that qualifies only in one window and not in adjacent ones is
  reported as unstable, not as qualified.

---

## Amendments

*(none — document frozen 2026-12-04)*

---

## Amendment 1 — 2026-12-04

Added at the analytical partner's direction. The original specification above
is unchanged; this amendment adds requirements and records a holdout exposure.

### 1.1 Entry gating on calibrated probability

- Minimum calibrated directional probability for entry: **60%**.
- Minimum advantage over the opposite direction: **20 percentage points**.

Both apply only once probabilities are calibrated. Until then no entry gate
based on probability is active, and outputs remain experimental directional
scores.

### 1.2 Additional evidence thresholds

- Minimum share of profitable walk-forward folds: **75%**.
- Minimum Brier skill score against the unconditional baseline: **5%**.

### 1.3 Dataset boundary embargo

- Embargo between adjacent windows: **24 hours**.
- Any observation whose outcome window overlaps the following window is
  **purged**, not merely embargoed. A 24h-horizon label formed less than 24h
  before a boundary is dropped from the earlier window.

### 1.4 Secondary experiment — stop and target

- Stop distance: **1 × horizon-specific ATR(14)**.
- Target distance: **2 × horizon-specific ATR(14)**.
- Maximum holding period: the forecast horizon.
- If stop and target are both touched within the same execution candle,
  assume the **stop was hit first**. This is a deliberate pessimistic
  tie-break; intrabar sequence is unknowable at candle resolution.

### 1.5 Venue labelling

Results produced from Binance historical data are never described as
validated Hyperliquid profitability. Research venue and execution venue are
reported separately in every result table.

### 1.6 Historical availability, verified

Checked against the archive rather than assumed:

- Binance **spot** BTCUSDT klines begin **2017-08**.
- Binance **USD-M futures** BTCUSDT klines begin **2020-01**.
- Futures funding rate history begins **2020-01**.

The two do not share a start date. Any experiment combining spot and futures
features is therefore bounded by the futures start, not the spot start.

### 1.7 Holdout exposure — disclosed

**The Jan–Nov 2026 holdout is burned and is no longer a valid holdout.**

Before this amendment, while validating the labelling code, the engineer ran
a neutral-band and class-balance distribution analysis over **August 2026 and
October 2026** BTCUSDT 1h data. That is holdout data under the original
specification. What was observed was distributional only — base rates by
horizon, median band width, and the share of bars sitting at the 25 bp floor.
No strategy rule, parameter or threshold was selected or altered on the basis
of it, and the horizon-ATR correction it prompted was a conformance fix to
match this specification, not a performance improvement.

Nevertheless, the original specification states that inspected holdout data
is declared burned rather than quietly reused, so:

- The Jan–Nov 2026 period is **reclassified from holdout to in-sample**.
- Primary out-of-sample evidence is the walk-forward test windows.
- No result over Jan–Nov 2026 may be presented as untouched-holdout
  performance.
- A genuine holdout must be reserved from data not yet observed — that is,
  periods after 2026-10, as they become available.

### 1.8 Data integrity findings

- The archive switched epoch fields from **milliseconds to microseconds**
  during 2025; both vintages are present and the unit is detected per file.
- Later files carry a **header row with different column names**
  (`count`, `taker_buy_volume`, `taker_buy_quote_volume`); these are aliased
  onto the canonical names.
- Loaded coverage, 2021-01-01 → 2026-10-31:
  spot 1h **51,106** rows, 7 gaps, 14 missing bars (99.973% complete);
  futures 1h **51,120** rows, 0 gaps (100%);
  spot 1m **3,066,127** rows, 7 gaps, 1,073 missing bars.
  Gaps are left as gaps and never interpolated.
