# Evaluation harness audit

Requested by the analytical partner, 2026-12-04. Eight checks against the
Experiment A harness. Four defects found, all now fixed in the Experiment
B/D harness. None of them creates a false positive — every defect either
flattered nothing or made results look *worse* — but they are reported in
full, and Experiment A's verdict is unaffected.

---

## 1. Three-class Brier with calibrated UP / DOWN / NEUTRAL — **NOT SATISFIED**

Experiment A contained no probabilistic model. It scored discrete ±1 signals
as 0/1 probabilities of UP, which is a binary Brier on a degenerate forecast.
The resulting scores (−0.76 to −4.53 skill) say only that a hard 0/1 call is
a terrible probability estimate.

**Status:** this was already labelled "experimental" and "not probabilities"
in the Experiment A report. Proper three-class Brier over calibrated
{UP, DOWN, NEUTRAL} is implemented in the new harness:

```
BS = (1/N) Σ_i Σ_{k∈{UP,DOWN,NEUTRAL}} (p_ik − y_ik)²
```

with skill measured against the unconditional three-class base rate.

## 2. Binary Brier not presented as three-class calibration — **SATISFIED**

The Experiment A report states the limitation explicitly and draws no
calibration conclusion from it. No correction needed.

## 3. Timestamps crossing fold boundaries — **DEFECT, FIXED**

Experiment A purged signals using the signal bar's **open** time:

```python
end = s.test_end - horizon
keep |= (t >= start) & (t < end)
```

But a signal on the bar opening at `t` is acted on after that bar *closes*,
entry is a further 60 s later, and exit is one horizon after the close:

```
exit ≈ t + bar_length + 60s + horizon
```

So an executed trade could finish up to **1 hour and 60 seconds past
`test_end`**, plus any fill slippage across a data gap. Outcomes therefore
leaked marginally into the following window.

**Fixed:** the purge condition is now stated on the realized exit time,

```
t + bar_length + EXECUTION_DELAY + horizon ≤ test_end
```

and the simulator additionally refuses any fill beyond the window end.

**Materiality:** small — it affects at most one signal per fold per horizon
(15 folds × 3 horizons). It cannot have created the negative result.

## 4. Bootstrap block definition inconsistent — **DEFECT, FIXED**

Blocks were passed as `block=horizon_bars`, i.e. a count of **trades**, while
the intent in the spec is a block at least as long as the **horizon in
elapsed time**. Because overlapping positions are already prohibited, trades
at the 24h horizon are ~24 h apart, so `block=24` meant roughly 24 *days* of
dependence, while at 1h `block=1` meant no blocking at all. The two horizons
were not measured on the same footing.

**Fixed:** the block is now defined in elapsed time (default 7 days) and
converted to a trade count per strategy from that ledger's own median
inter-trade spacing, so every horizon gets a comparable dependence window.
The three-block minimum guard added earlier is retained.

## 5. Empty folds not disclosed — **DEFECT, FIXED**

`fold_breakdown` silently skipped folds containing no trades:

```python
if sub.empty:
    continue
```

so `profitable_fold_rate` was computed over *populated* folds only. A
strategy trading in 3 of 15 folds and profitable in 2 reported 67%, not 13%.

**Fixed:** every fold is now reported with its trade count, empty folds are
listed explicitly, and the profitable-fold rate is reported both ways —
over populated folds and over all folds — with the all-folds figure used for
the 75% gate.

**Materiality:** this made sparse strategies look *better* than they were.
No strategy reached the 75% gate under either definition.

## 6. Repeated always-long trades vs true buy-and-hold — **DEFECT, FIXED**

`baseline_always_long` re-entered every bar and paid round-trip costs each
time — 32,478 separate cost charges at the 1h horizon. That is not
buy-and-hold; it is a pathologically overtraded long. It understates the
passive benchmark enormously.

**Fixed:** a genuine `buy_and_hold` benchmark is added, entering once at the
start of each test window and exiting once at the end, paying costs twice.
The repeated-entry version is retained under the clearer name
`baseline_always_long_repeated`, since it is still the right control for
"what does paying costs this often do to you".

## 7. Baseline comparison on matched timestamps — **DEFECT, FIXED**

Strategies traded selectively while baselines traded every bar, so aggregate
comparisons were across different timestamp sets. A strategy active only in
calm periods was being compared against a baseline active everywhere.

**Fixed:** for every strategy the harness now also computes an
`always_long_matched` and `random_matched` baseline restricted to **exactly
the strategy's own entry timestamps**, so the comparison isolates signal
value from exposure selection.

## 8. Feature timestamps reflect real availability — **SATISFIED for A,
EXTENDED for B/D**

Experiment A's features were all derived from OHLCV and lagged one bar,
verified by a tampering test: altering future bars does not change earlier
feature values.

The new datasets need more care, and are handled as follows:

- **Open interest** is published by Binance on a 5-minute grid. It is joined
  **as-of, backwards** onto the hourly bar, using only observations stamped
  at or before the bar close, then lagged one bar.
- **Funding** settles every 8 hours. The rate applying to a bar is the last
  rate **already settled** at or before that bar's close; the upcoming rate
  is never used.
- **CVD** is derived from the same closed candle as the rest of the OHLCV
  features and inherits the one-bar lag.

A regression test asserts that the as-of join never pulls a value stamped
after the bar close.

---

## Effect on the Experiment A verdict

None. Defects 3 and 5 are immaterial or favourable to the strategies;
defects 6 and 7 made the *baselines* look worse, not the strategies better.
Experiment A remains **NO-GO at all three horizons**, and the corrected
buy-and-hold benchmark strengthens rather than weakens that conclusion.

## Burned-holdout fold identification

The Jan–Nov 2026 inspection (August and October 2026, distributional only)
overlaps the test windows of the final walk-forward folds. With 15 folds
beginning 2021-01-01 on an 18/6/3 schedule, the test windows reaching into
2026 are:

| Fold | Test window | Burned |
|---|---|---|
| 11 | 2025-10-01 → 2026-01-01 | partial (Jan 2026 boundary) |
| 12 | 2026-01-01 → 2026-04-01 | yes |
| 13 | 2026-04-01 → 2026-07-01 | yes |
| 14 | 2026-07-01 → 2026-10-01 | yes (includes Aug 2026) |
| 15 | 2026-10-01 → 2027-01-01 | yes (includes Oct 2026) |

Folds 0–10 (test windows 2023-01-01 → 2025-10-01) are unaffected and remain
clean development evidence. Results are reported both over all folds and
over folds 0–10 only.
