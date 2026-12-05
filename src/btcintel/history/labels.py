"""
Outcome labelling and walk-forward splitting, per BACKTEST_SPEC.md.

The neutral band and the look-ahead controls live here because they are the
two places a directional study most easily fools itself. Both are implemented
so that violating them requires changing this file, not merely forgetting a
precaution elsewhere.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

#: Floor on the neutral band, per spec: 25 basis points.
BAND_FLOOR = 0.0025
#: ATR multiplier, per spec.
BAND_ATR_MULT = 0.25
#: ATR lookback, per spec.
ATR_PERIOD = 14

UP, DOWN, NEUTRAL = "UP", "DOWN", "NEUTRAL"


def true_range(df: pd.DataFrame) -> pd.Series:
    """Wilder true range from high, low and the PREVIOUS close."""
    prev_close = df["close"].shift(1)
    a = df["high"] - df["low"]
    b = (df["high"] - prev_close).abs()
    c = (df["low"] - prev_close).abs()
    return pd.concat([a, b, c], axis=1).max(axis=1)


def atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    """
    Simple-average ATR over closed candles only.

    The value at row i uses rows up to and including i. Callers that need a
    value known *before* row i must shift it themselves; `label_outcomes`
    does exactly that.
    """
    tr = true_range(df)
    return tr.rolling(window=period, min_periods=period).mean()


def horizon_atr(
    df: pd.DataFrame, horizon_bars: int, period: int = ATR_PERIOD
) -> pd.Series:
    """
    ATR(14) computed on HORIZON-period candles, mapped back onto base bars.

    The spec calls for "horizon-specific ATR(14)", which means the ATR of
    4h candles for a 4h forecast — not the ATR of the 1h candles the frame
    happens to be stored in. The two differ by roughly the square root of
    the ratio of periods, so using the base interval makes the band far too
    narrow and the ATR term stops binding at all.

    Resampling is right-closed and right-labelled, and the result is shifted
    by one horizon bar before being forward-filled onto the base index, so a
    decision at bar i only ever sees horizon bars that closed at or before i.
    """
    if horizon_bars <= 1:
        return atr(df, period).shift(1)

    base = df.set_index("open_time")
    step = base.index.to_series().diff().median()
    rule = step * horizon_bars

    agg = base.resample(rule, closed="left", label="left").agg(
        {"high": "max", "low": "min", "close": "last"}
    ).dropna()

    h_atr = atr(agg, period).shift(1)
    # Align back to base bars without letting a value apply before its
    # horizon bar has closed.
    mapped = h_atr.reindex(base.index, method="ffill")
    return pd.Series(mapped.to_numpy(), index=df.index)


def neutral_band(
    df: pd.DataFrame, period: int = ATR_PERIOD, horizon_bars: int = 1
) -> pd.Series:
    """
    Band width as a fraction of price: max(25bp, 0.25 * ATR14_H / price).

    Uses only information available at the decision candle: the ATR and the
    reference price are both lagged, so the band for a decision made at the
    close of bar i is built from bars up to i, never from the move being
    predicted.
    """
    a = horizon_atr(df, horizon_bars, period)
    price = df["close"].shift(1)
    atr_component = BAND_ATR_MULT * (a / price)
    return np.maximum(BAND_FLOOR, atr_component)


def label_outcomes(
    df: pd.DataFrame, horizon_bars: int, period: int = ATR_PERIOD
) -> pd.DataFrame:
    """
    Label each bar's forward outcome as UP, DOWN or NEUTRAL.

    `horizon_bars` is the horizon expressed in bars of this frame's interval.
    The label for bar i compares close[i+horizon] with close[i]; the band is
    derived only from data available at or before bar i. The last
    `horizon_bars` rows have no realized outcome and are labelled NaN rather
    than dropped silently, so the caller can see how many were unlabelable.
    """
    if horizon_bars < 1:
        raise ValueError("horizon_bars must be >= 1")

    out = df.copy()
    band = neutral_band(out, period, horizon_bars=horizon_bars)
    fwd = out["close"].shift(-horizon_bars)
    ret = (fwd - out["close"]) / out["close"]

    label = pd.Series(pd.NA, index=out.index, dtype="object")
    known = ret.notna() & band.notna()
    label[known & (ret > band)] = UP
    label[known & (ret < -band)] = DOWN
    label[known & (ret.abs() <= band)] = NEUTRAL

    out["forward_return"] = ret
    out["neutral_band"] = band
    out["outcome"] = label
    out["outcome_known"] = known
    return out


def class_balance(labelled: pd.DataFrame) -> dict:
    """Base rates, which every model must be compared against."""
    known = labelled[labelled["outcome_known"]]
    n = len(known)
    if n == 0:
        return {"n": 0}
    counts = known["outcome"].value_counts()
    return {
        "n": n,
        "up": int(counts.get(UP, 0)),
        "down": int(counts.get(DOWN, 0)),
        "neutral": int(counts.get(NEUTRAL, 0)),
        "up_rate": round(float(counts.get(UP, 0)) / n, 6),
        "down_rate": round(float(counts.get(DOWN, 0)) / n, 6),
        "neutral_rate": round(float(counts.get(NEUTRAL, 0)) / n, 6),
        "majority_class_rate": round(float(counts.max()) / n, 6),
    }


@dataclass(frozen=True)
class Split:
    """One chronological walk-forward fold."""

    index: int
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    calib_start: pd.Timestamp
    calib_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "train": [self.train_start.isoformat(), self.train_end.isoformat()],
            "calibration": [self.calib_start.isoformat(), self.calib_end.isoformat()],
            "test": [self.test_start.isoformat(), self.test_end.isoformat()],
        }

    def assert_ordered(self) -> None:
        """Guard against any window overlapping or running backwards."""
        bounds = [
            self.train_start, self.train_end,
            self.calib_start, self.calib_end,
            self.test_start, self.test_end,
        ]
        for earlier, later in zip(bounds, bounds[1:]):
            if later < earlier:
                raise ValueError(f"split {self.index} windows out of order")


def walk_forward_splits(
    start: pd.Timestamp,
    end: pd.Timestamp,
    *,
    train_months: int = 18,
    calib_months: int = 6,
    test_months: int = 3,
) -> list[Split]:
    """
    Build strictly chronological folds per the spec: 18 / 6 / 3 months,
    rolling forward in `test_months` steps.

    Windows never overlap and the test window always follows both the
    training and calibration windows in time.
    """
    if end <= start:
        raise ValueError("end must be after start")

    splits: list[Split] = []
    mo = pd.DateOffset(months=1)
    train_start = pd.Timestamp(start)
    i = 0
    while True:
        train_end = train_start + mo * train_months
        calib_start = train_end
        calib_end = calib_start + mo * calib_months
        test_start = calib_end
        test_end = test_start + mo * test_months
        if test_end > end:
            break
        s = Split(i, train_start, train_end, calib_start, calib_end,
                  test_start, test_end)
        s.assert_ordered()
        splits.append(s)
        train_start = train_start + mo * test_months
        i += 1
    return splits


def slice_window(
    df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp,
    time_col: str = "open_time",
) -> pd.DataFrame:
    """Half-open [start, end) slice, so adjacent windows cannot share a bar."""
    m = (df[time_col] >= start) & (df[time_col] < end)
    return df.loc[m]
