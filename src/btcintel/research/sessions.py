"""
US trading-session construction and features for Experiment E.

Everything is defined in America/New_York and converted per date, so the
March and November daylight-saving transitions are handled by the timezone
database rather than a fixed offset. US session boundaries land on whole
UTC hours in both EST and EDT, so hourly bars align exactly.

Every feature is computed from data timestamped at or before the forecast
moment. The session ATR is lagged a full session.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TZ = "America/New_York"

OPEN_HOUR = 8
NOON_HOUR = 12
CLOSE_HOUR = 16

ASIA_START, ASIA_END = 20, 2        # prev day 20:00 -> 02:00
EURO_START, EURO_END = 2, 8


def to_et(bars: pd.DataFrame) -> pd.DataFrame:
    """Attach America/New_York calendar columns to UTC-stamped bars."""
    out = bars.copy()
    et = out["open_time"].dt.tz_convert(TZ)
    out["et_time"] = et
    out["et_date"] = et.dt.normalize()
    out["et_hour"] = et.dt.hour
    out["weekday"] = et.dt.dayofweek          # 0 = Monday
    return out


def _window_day(df: pd.DataFrame, start_h: int, end_h: int) -> pd.Series:
    """
    Map each bar to the session date whose window it belongs to.

    A window that wraps midnight (start > end) assigns evening bars to the
    following session date.
    """
    if start_h < end_h:
        inside = (df["et_hour"] >= start_h) & (df["et_hour"] < end_h)
        return df["et_date"].where(inside)
    evening = df["et_hour"] >= start_h
    morning = df["et_hour"] < end_h
    day = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, America/New_York]")
    day[evening] = df.loc[evening, "et_date"] + pd.Timedelta(days=1)
    day[morning] = df.loc[morning, "et_date"]
    return day


def _agg_window(df: pd.DataFrame, day: pd.Series, prefix: str) -> pd.DataFrame:
    """OHLCV, CVD and taker-ratio aggregates for one labelled window."""
    sub = df.loc[day.notna()].copy()
    sub["_day"] = day[day.notna()]
    g = sub.groupby("_day", sort=True)
    out = pd.DataFrame({
        f"{prefix}_open": g["open"].first(),
        f"{prefix}_high": g["high"].max(),
        f"{prefix}_low": g["low"].min(),
        f"{prefix}_close": g["close"].last(),
        f"{prefix}_volume": g["volume"].sum(),
        f"{prefix}_bars": g["close"].size(),
    })
    if "cvd_delta" in sub.columns:
        out[f"{prefix}_cvd"] = g["cvd_delta"].sum()
    if "taker_buy_base" in sub.columns:
        out[f"{prefix}_taker_buy"] = g["taker_buy_base"].sum()
    out[f"{prefix}_return"] = out[f"{prefix}_close"] / out[f"{prefix}_open"] - 1.0
    out[f"{prefix}_range"] = (
        (out[f"{prefix}_high"] - out[f"{prefix}_low"]) / out[f"{prefix}_open"]
    )
    return out


def _session_atr(sessions: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    ATR(14) on completed US session candles, lagged one session.

    Row D holds the ATR of sessions that closed strictly before D.
    """
    prev_close = sessions["us_close"].shift(1)
    a = sessions["us_high"] - sessions["us_low"]
    b = (sessions["us_high"] - prev_close).abs()
    c = (sessions["us_low"] - prev_close).abs()
    tr = pd.concat([a, b, c], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=period).mean().shift(1)


def _hour_price(df: pd.DataFrame, hour: int, col: str = "open") -> pd.Series:
    """The bar opening at a given ET hour, indexed by session date."""
    m = df["et_hour"] == hour
    s = df.loc[m].set_index("et_date")[col]
    return s[~s.index.duplicated(keep="first")]


def build_sessions(
    spot: pd.DataFrame,
    fut: pd.DataFrame,
    oi: pd.DataFrame,
    funding: pd.DataFrame,
) -> pd.DataFrame:
    """
    One row per US session date, with features and realized outcomes.

    Sessions missing any of the 08:00 / 12:00 / 16:00 reference bars, or
    without a complete 8-bar session window, are dropped and counted by the
    caller via the `complete` flag.
    """
    s = to_et(spot)
    f = to_et(fut)

    us_day = _window_day(s, OPEN_HOUR, CLOSE_HOUR)
    on_day = _window_day(s, CLOSE_HOUR, OPEN_HOUR)
    as_day = _window_day(s, ASIA_START, ASIA_END)
    eu_day = _window_day(s, EURO_START, EURO_END)

    us = _agg_window(s, us_day, "us")
    on = _agg_window(s, on_day, "on")
    asia = _agg_window(s, as_day, "asia")
    euro = _agg_window(s, eu_day, "euro")
    on_fut = _agg_window(f, _window_day(f, CLOSE_HOUR, OPEN_HOUR), "onfut")

    df = us.join([on, asia, euro, on_fut], how="left")

    # Reference prices, taken as bar opens so they match execution.
    df["p_open"] = _hour_price(s, OPEN_HOUR)
    df["p_noon"] = _hour_price(s, NOON_HOUR)
    df["p_close"] = _hour_price(s, CLOSE_HOUR)
    # 16:00 may be missing on the final day; fall back to the session close.
    df["p_close"] = df["p_close"].fillna(df["us_close"])

    df["weekday"] = df.index.dayofweek
    df["is_weekday"] = df["weekday"] < 5
    df["complete"] = (
        (df["us_bars"] == 8)
        & df["p_open"].notna()
        & df["p_noon"].notna()
        & df["p_close"].notna()
    )

    df["session_atr"] = _session_atr(df)
    df["session_atr_pct"] = df["session_atr"] / df["p_open"]

    # ---- features ----------------------------------------------------
    # Returns of windows that completed before 08:00.
    df["asia_return"] = df["asia_return"]
    df["euro_return"] = df["euro_return"]
    df["overnight_return"] = df["on_return"]
    df["prev_us_return"] = df["us_return"].shift(1)
    df["prev_us_direction"] = np.sign(df["prev_us_return"])
    df["mom_2"] = df["us_close"].shift(1) / df["us_close"].shift(3) - 1.0
    df["mom_5"] = df["us_close"].shift(1) / df["us_close"].shift(6) - 1.0

    df["overnight_range"] = df["on_range"]
    df["overnight_range_rel"] = (
        df["on_range"] / df["on_range"].rolling(20, min_periods=20).median()
    )
    df["overnight_vol"] = df["on_range"] / np.sqrt(16.0)

    # Order flow over the overnight window, normalized by its own volume.
    df["on_cvd_norm"] = df["on_cvd"] / df["on_volume"].replace(0, np.nan)
    df["onfut_cvd_norm"] = (
        df["onfut_cvd"] / df["onfut_volume"].replace(0, np.nan)
    )
    df["on_cvd_divergence"] = df["on_cvd_norm"] - df["onfut_cvd_norm"]
    df["on_taker_ratio"] = df["on_taker_buy"] / df["on_volume"].replace(0, np.nan)
    df["onfut_taker_ratio"] = (
        df["onfut_taker_buy"] / df["onfut_volume"].replace(0, np.nan)
    )

    # Price location at 08:00.
    df["vs_prev_high"] = df["p_open"] / df["us_high"].shift(1) - 1.0
    df["vs_prev_low"] = df["p_open"] / df["us_low"].shift(1) - 1.0
    rng = (df["on_high"] - df["on_low"]).replace(0, np.nan)
    df["pos_in_on_range"] = (df["p_open"] - df["on_low"]) / rng
    on_vwap = (df["on_high"] + df["on_low"] + df["on_close"]) / 3.0
    df["dist_on_vwap"] = df["p_open"] / on_vwap - 1.0

    # Structure over the overnight window relative to the prior session.
    df["swept_prev_high"] = (
        (df["on_high"] > df["us_high"].shift(1)) & (df["p_open"] < df["us_high"].shift(1))
    ).astype(float)
    df["swept_prev_low"] = (
        (df["on_low"] < df["us_low"].shift(1)) & (df["p_open"] > df["us_low"].shift(1))
    ).astype(float)
    df["bos_up"] = (df["p_open"] > df["us_high"].shift(1)).astype(float)
    df["bos_down"] = (df["p_open"] < df["us_low"].shift(1)).astype(float)

    df["on_volume_rel"] = (
        df["on_volume"] / df["on_volume"].rolling(20, min_periods=20).median()
    )

    # ---- derivatives, joined as-of at 08:00 and at noon ---------------
    df = _attach_asof(df, s, oi, funding)

    # ---- noon-specific features ---------------------------------------
    morning = _agg_window(s, _window_day(s, OPEN_HOUR, NOON_HOUR), "am")
    df = df.join(morning[["am_return", "am_range", "am_volume", "am_cvd",
                          "am_high", "am_low"]], how="left")
    df["am_cvd_norm"] = df["am_cvd"] / df["am_volume"].replace(0, np.nan)
    df["noon_vs_open"] = df["p_noon"] / df["p_open"] - 1.0
    df["noon_pos_in_am_range"] = (
        (df["p_noon"] - df["am_low"]) /
        (df["am_high"] - df["am_low"]).replace(0, np.nan)
    )

    # ---- outcomes -------------------------------------------------------
    for tag, price_col, label in (
        ("am", "p_open", "outcome_am"),
        ("pm", "p_noon", "outcome_pm"),
    ):
        r = df["p_close"] / df[price_col] - 1.0
        band = np.maximum(0.0025, 0.25 * df["session_atr"] / df[price_col])
        df[f"return_{tag}"] = r
        df[f"band_{tag}"] = band
        df[label] = np.where(
            r > band, "UP", np.where(r < -band, "DOWN", "NEUTRAL")
        )
        df.loc[r.isna() | band.isna(), label] = None

    return df


def _attach_asof(
    df: pd.DataFrame, s: pd.DataFrame, oi: pd.DataFrame, funding: pd.DataFrame
) -> pd.DataFrame:
    """Join OI and funding as of 08:00 ET, plus an overnight OI change."""
    open_bars = s[s["et_hour"] == OPEN_HOUR][["et_date", "open_time"]].copy()
    open_bars = open_bars.drop_duplicates("et_date").sort_values("open_time")
    open_bars["key"] = open_bars["open_time"].astype("datetime64[ns, UTC]")

    def asof(src: pd.DataFrame, tcol: str, cols: list[str]) -> pd.DataFrame:
        right = src[[tcol] + cols].copy()
        right[tcol] = right[tcol].astype("datetime64[ns, UTC]")
        m = pd.merge_asof(
            open_bars.sort_values("key"), right.sort_values(tcol),
            left_on="key", right_on=tcol, direction="backward",
        )
        return m.set_index("et_date")[cols]

    oi_now = asof(oi, "oi_time", ["sum_open_interest"])
    df = df.join(oi_now.rename(columns={"sum_open_interest": "oi_btc"}), how="left")
    df["oi_change_overnight"] = df["oi_btc"].pct_change()
    df["oi_change_24h"] = df["oi_btc"].pct_change(1)
    df["oi_zscore_7d"] = (
        (df["oi_btc"] - df["oi_btc"].rolling(7, min_periods=7).mean())
        / df["oi_btc"].rolling(7, min_periods=7).std()
    )

    fnd = asof(funding, "funding_time", ["funding_rate"])
    df = df.join(fnd, how="left")
    df["funding_pct_90d"] = df["funding_rate"].rolling(90, min_periods=90).rank(pct=True)
    return df


#: Feature groups per the specification. M0 is a fixed baseline with no
#: features; it emits training class frequencies.
MOMENTUM = ["asia_return", "euro_return", "overnight_return",
            "prev_us_return", "mom_2", "mom_5"]

MEAN_REVERSION = ["pos_in_on_range", "dist_on_vwap", "vs_prev_high",
                  "vs_prev_low", "overnight_range_rel"]

STRUCTURE = ["overnight_range", "overnight_vol", "session_atr_pct",
             "swept_prev_high", "swept_prev_low", "bos_up", "bos_down",
             "on_volume_rel", "prev_us_direction"]

DERIVATIVES = ["oi_change_overnight", "oi_zscore_7d",
               "funding_rate", "funding_pct_90d"]

CVD = ["on_cvd_norm", "onfut_cvd_norm", "on_cvd_divergence",
       "on_taker_ratio", "onfut_taker_ratio"]

NOON_EXTRA = ["am_return", "am_range", "am_cvd_norm", "noon_vs_open",
              "noon_pos_in_am_range"]

MODELS: dict[str, list[str]] = {
    "M0_unconditional": [],
    "M1_momentum": MOMENTUM,
    "M2_mean_reversion": MEAN_REVERSION,
    "M3_ohlcv_structure": MOMENTUM + MEAN_REVERSION + STRUCTURE,
    "M4_plus_derivatives": MOMENTUM + MEAN_REVERSION + STRUCTURE + DERIVATIVES,
    "M5_plus_cvd": MOMENTUM + MEAN_REVERSION + STRUCTURE + DERIVATIVES + CVD,
}
