"""
Structure features derived from OHLCV alone (Experiment A).

Every feature is computed from candles that have already closed and is then
lagged by one bar before use, so a decision taken at the close of bar i can
only ever see bars up to and including i. `assert_no_lookahead` in the test
suite enforces this by tampering with future bars and checking that earlier
feature values do not move.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from btcintel.history.labels import atr


def swing_points(df: pd.DataFrame, left: int = 2, right: int = 2) -> pd.DataFrame:
    """
    Fractal swing highs and lows.

    A swing is only *confirmed* `right` bars after it forms, so the confirmed
    columns are shifted by `right`. Using the unshifted version would let a
    strategy trade a pivot it could not yet have seen.
    """
    high, low = df["high"], df["low"]
    is_high = high == high.rolling(left + right + 1, center=True).max()
    is_low = low == low.rolling(left + right + 1, center=True).min()

    out = pd.DataFrame(index=df.index)
    out["swing_high"] = np.where(is_high, high, np.nan)
    out["swing_low"] = np.where(is_low, low, np.nan)
    # Confirmed only after `right` further bars have printed.
    out["last_swing_high"] = out["swing_high"].ffill().shift(right)
    out["last_swing_low"] = out["swing_low"].ffill().shift(right)
    return out


def rolling_vwap(df: pd.DataFrame, window: int) -> pd.Series:
    """Rolling VWAP over closed bars, using the candle's typical price."""
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    pv = (tp * df["volume"]).rolling(window, min_periods=window).sum()
    v = df["volume"].rolling(window, min_periods=window).sum()
    return pv / v.replace(0, np.nan)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Assemble the Experiment A feature set.

    Everything returned is already lagged one bar: row i holds what was
    knowable at the close of bar i, usable for a decision acted on after it.
    """
    f = pd.DataFrame(index=df.index)
    f["open_time"] = df["open_time"]
    f["close"] = df["close"]

    c = df["close"]

    # --- trend ---
    for n in (24, 96):
        f[f"sma_{n}"] = c.rolling(n, min_periods=n).mean().shift(1)
        f[f"above_sma_{n}"] = (c.shift(1) > f[f"sma_{n}"]).astype("float")

    # --- momentum ---
    for n in (6, 24):
        f[f"roc_{n}"] = (c.shift(1) / c.shift(1 + n) - 1.0)

    # --- volatility ---
    a = atr(df, 14).shift(1)
    f["atr_14"] = a
    f["atr_pct"] = a / c.shift(1)
    f["atr_ratio"] = a / a.rolling(96, min_periods=96).mean()

    # --- range / breakout ---
    for n in (24, 96):
        f[f"hh_{n}"] = df["high"].rolling(n, min_periods=n).max().shift(1)
        f[f"ll_{n}"] = df["low"].rolling(n, min_periods=n).min().shift(1)

    # --- vwap deviation ---
    for n in (24, 96):
        vw = rolling_vwap(df, n).shift(1)
        f[f"vwap_{n}"] = vw
        f[f"vwap_dev_{n}"] = (c.shift(1) - vw) / vw

    # --- structure ---
    sw = swing_points(df)
    f["last_swing_high"] = sw["last_swing_high"]
    f["last_swing_low"] = sw["last_swing_low"]

    prev_high = df["high"].shift(1)
    prev_low = df["low"].shift(1)
    prev_close = c.shift(1)

    # Liquidity sweep: the previous bar traded through a confirmed swing but
    # closed back inside it. Both legs use already-closed bars.
    f["swept_high"] = (
        (prev_high > f["last_swing_high"]) & (prev_close < f["last_swing_high"])
    ).astype("float")
    f["swept_low"] = (
        (prev_low < f["last_swing_low"]) & (prev_close > f["last_swing_low"])
    ).astype("float")

    # Break of structure: a close beyond the confirmed swing.
    f["bos_up"] = (prev_close > f["last_swing_high"]).astype("float")
    f["bos_down"] = (prev_close < f["last_swing_low"]).astype("float")

    # Displacement: an unusually large closed bar relative to recent ATR.
    body = (c - df["open"]).abs().shift(1)
    f["displacement"] = body / a
    f["displacement_up"] = (
        ((c.shift(1) - df["open"].shift(1)) > 0) & (f["displacement"] > 1.5)
    ).astype("float")
    f["displacement_down"] = (
        ((c.shift(1) - df["open"].shift(1)) < 0) & (f["displacement"] > 1.5)
    ).astype("float")

    # --- session ---
    f["hour_utc"] = df["open_time"].dt.hour
    return f
