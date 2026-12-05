"""
Tests for historical loading, CVD reconstruction, labelling and splits.

The kline fixtures are real rows decoded from
BTCUSDT-1h-2017-08.zip (data.binance.vision) on 2026-12-04.
"""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from btcintel.history.klines import (
    COLUMNS,
    KlineSchemaError,
    coverage,
    load_zip,
    parse_kline_csv,
)
from btcintel.history.labels import (
    BAND_FLOOR,
    horizon_atr,
    DOWN,
    NEUTRAL,
    UP,
    atr,
    class_balance,
    label_outcomes,
    neutral_band,
    slice_window,
    walk_forward_splits,
)

# Real rows from the Binance archive (ms timestamps, no header).
REAL_ROWS = (
    "1502942400000,4261.48000000,4313.62000000,4261.32000000,4308.83000000,"
    "47.18100900,1502945999999,202366.13839304,171,35.16050300,"
    "150952.47794304,7887.63551305\n"
    "1502946000000,4308.83000000,4328.69000000,4291.37000000,4315.32000000,"
    "23.23491600,1502949599999,100304.82356749,102,21.44807100,"
    "92608.27972836,8039.26240152\n"
    "1503583200000,4173.11000000,4250.90000000,4157.74000000,4221.00000000,"
    "52.31597500,1503586799999,219460.65263933,402,21.28775200,"
    "89351.53774648,14131.14036137\n"
)


def load_real() -> pd.DataFrame:
    return parse_kline_csv(REAL_ROWS, symbol="BTCUSDT", interval="1h")


# ---- schema and parsing --------------------------------------------------

def test_parses_verified_twelve_column_schema():
    df = load_real()
    assert len(df) == 3
    for c in COLUMNS:
        assert c in df.columns
    assert df["open_time"].dt.tz is not None
    assert str(df["open_time"].dt.tz) == "UTC"


def test_first_row_matches_decoded_archive_values():
    r = load_real().iloc[0]
    assert r["open"] == pytest.approx(4261.48)
    assert r["close"] == pytest.approx(4308.83)
    assert r["volume"] == pytest.approx(47.181009)
    assert r["taker_buy_base"] == pytest.approx(35.160503)
    assert r["trades"] == 171
    assert r["open_time"] == pd.Timestamp("2017-08-17 04:00:00", tz="UTC")


def test_cvd_reconstruction_matches_hand_calculation():
    """cvd_delta = 2*taker_buy - volume, the whole basis of historical CVD."""
    df = load_real()
    assert df["cvd_delta"].iloc[0] == pytest.approx(2 * 35.160503 - 47.181009)
    assert df["cvd_delta"].iloc[0] == pytest.approx(23.139997)
    assert df["taker_sell_base"].iloc[0] == pytest.approx(12.020506)
    assert df["taker_buy_ratio"].iloc[0] == pytest.approx(0.7452, abs=1e-4)


def test_cvd_sign_follows_aggressor_direction():
    df = load_real()
    assert df["cvd_delta"].iloc[0] > 0   # buy ratio 0.745
    assert df["cvd_delta"].iloc[2] < 0   # buy ratio 0.407
    assert df["cvd_delta"].iloc[2] == pytest.approx(-9.740471)


def test_cumulative_cvd_is_running_sum():
    df = load_real()
    assert df["cvd_cumulative"].iloc[-1] == pytest.approx(df["cvd_delta"].sum())


def test_cvd_resolution_is_labelled_candle_not_tick():
    """Guards against this being mistaken for tick-level CVD later."""
    assert (load_real()["cvd_resolution"] == "candle").all()


def test_header_variant_is_accepted():
    with_header = ",".join(COLUMNS) + "\n" + REAL_ROWS
    df = parse_kline_csv(with_header, symbol="BTCUSDT", interval="1h")
    assert len(df) == 3
    assert df["taker_buy_base"].iloc[0] == pytest.approx(35.160503)


def test_microsecond_timestamps_are_detected():
    """Binance switched the archive to microsecond epochs in 2025."""
    lines = []
    for ln in REAL_ROWS.strip().split("\n"):
        f = ln.split(",")
        f[0] = str(int(f[0]) * 1000)   # open_time  ms -> us
        f[6] = str(int(f[6]) * 1000)   # close_time ms -> us
        lines.append(",".join(f))
    df = parse_kline_csv("\n".join(lines) + "\n", symbol="BTCUSDT", interval="1h")
    assert df["open_time"].iloc[0] == pd.Timestamp("2017-08-17 04:00:00", tz="UTC")
    assert df["cvd_delta"].iloc[0] == pytest.approx(23.139997)


def test_missing_columns_raise_rather_than_guess():
    broken = "1502942400000,4261.48,4313.62\n"
    with pytest.raises(KlineSchemaError, match="expected 12 columns"):
        parse_kline_csv(broken, symbol="BTCUSDT", interval="1h")


def test_impossible_taker_volume_is_flagged_not_dropped():
    """taker_buy > volume cannot happen; it must be visible, not silent."""
    bad = (
        "1503586800000,4315.32000000,4320.00000000,4300.00000000,4310.00000000,"
        "10.00000000,1503590399999,43150.00000000,50,99.00000000,"
        "426800.00000000,0\n"
    )
    df = parse_kline_csv(REAL_ROWS + bad, symbol="BTCUSDT", interval="1h")
    assert len(df) == 4
    assert bool(df["row_valid"].iloc[-1]) is False
    assert bool(df["row_valid"].iloc[0]) is True


def test_duplicate_open_times_are_collapsed():
    df = parse_kline_csv(REAL_ROWS + REAL_ROWS, symbol="BTCUSDT", interval="1h")
    assert len(df) == 3


def test_rows_are_sorted_chronologically():
    reversed_rows = "\n".join(reversed(REAL_ROWS.strip().split("\n"))) + "\n"
    df = parse_kline_csv(reversed_rows, symbol="BTCUSDT", interval="1h")
    assert df["open_time"].is_monotonic_increasing


def test_load_zip_roundtrip(tmp_path):
    p = tmp_path / "BTCUSDT-1h-2017-08.zip"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("BTCUSDT-1h-2017-08.csv", REAL_ROWS)
    p.write_bytes(buf.getvalue())

    df = load_zip(p, symbol="BTCUSDT", interval="1h")
    assert len(df) == 3
    assert df["cvd_delta"].iloc[0] == pytest.approx(23.139997)


# ---- coverage ------------------------------------------------------------

def _synthetic(n: int, interval_s: int = 3600, start="2026-01-01") -> pd.DataFrame:
    t = pd.date_range(start, periods=n, freq=f"{interval_s}s", tz="UTC")
    price = pd.Series(np.linspace(40_000, 50_000, n))
    rows = pd.DataFrame({
        "open_time": t,
        "open": price, "high": price * 1.004, "low": price * 0.996,
        "close": price,
        "volume": 100.0, "close_time": t + pd.Timedelta(seconds=interval_s - 1),
        "quote_volume": price * 100, "trades": 500,
        "taker_buy_base": 60.0, "taker_buy_quote": price * 60, "ignore": 0,
    })
    from btcintel.history.klines import augment
    return augment(rows, symbol="BTCUSDT", interval="1h").reset_index(drop=True)


def test_coverage_reports_complete_history():
    df = _synthetic(100)
    rep = coverage(df, symbol="BTCUSDT", interval="1h")
    assert rep.rows == 100
    assert rep.missing_rows == 0
    assert rep.gap_count == 0
    assert rep.completeness == pytest.approx(1.0)


def test_coverage_detects_gaps_rather_than_filling_them():
    df = _synthetic(100).drop(index=range(40, 50)).reset_index(drop=True)
    rep = coverage(df, symbol="BTCUSDT", interval="1h")
    assert rep.rows == 90
    assert rep.missing_rows == 10
    assert rep.gap_count == 1
    assert rep.largest_gap == pd.Timedelta(hours=11)
    assert rep.completeness < 1.0
    assert "largest_gap" in rep.as_dict()


# ---- labelling -----------------------------------------------------------

def test_atr_needs_full_warmup_before_emitting():
    df = _synthetic(20)
    a = atr(df, period=14)
    assert a.iloc[:13].isna().all()
    assert a.iloc[14:].notna().all()


def test_band_floor_applies_in_quiet_markets():
    """A flat tape must not produce a vanishing neutral band."""
    n = 60
    t = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    flat = pd.DataFrame({
        "open_time": t, "open": 50_000.0, "high": 50_000.0,
        "low": 50_000.0, "close": 50_000.0, "volume": 10.0,
        "taker_buy_base": 5.0,
    })
    band = neutral_band(flat)
    assert band.dropna().eq(BAND_FLOOR).all()


def test_band_exceeds_floor_when_volatile():
    n = 60
    t = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(50_000.0, index=range(n))
    wide = pd.DataFrame({
        "open_time": t, "open": close, "high": close * 1.05,
        "low": close * 0.95, "close": close, "volume": 10.0,
        "taker_buy_base": 5.0,
    })
    assert neutral_band(wide).dropna().gt(BAND_FLOOR).all()


def test_labels_up_down_neutral_against_the_band():
    n = 40
    t = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(50_000.0, index=range(n))
    close.iloc[20] = 50_000.0
    close.iloc[21] = 51_000.0   # +2%, clearly beyond a 25bp floor
    close.iloc[30] = 50_000.0
    close.iloc[31] = 49_000.0   # -2%
    df = pd.DataFrame({
        "open_time": t, "open": close, "high": close, "low": close,
        "close": close, "volume": 10.0, "taker_buy_base": 5.0,
    })
    out = label_outcomes(df, horizon_bars=1)
    assert out["outcome"].iloc[20] == UP
    assert out["outcome"].iloc[30] == DOWN
    assert out["outcome"].iloc[18] == NEUTRAL  # after ATR warm-up, flat tape


def test_tail_rows_have_no_outcome_and_are_marked_unknown():
    df = _synthetic(50)
    out = label_outcomes(df, horizon_bars=4)
    assert out["outcome_known"].iloc[-4:].eq(False).all()
    assert out["outcome"].iloc[-4:].isna().all()


def test_labelling_uses_no_future_information_for_the_band():
    """
    Changing a bar's own high/low must not change the band applied at that
    bar, because the band is built from strictly prior candles.
    """
    df = _synthetic(60)
    base = neutral_band(df).iloc[40]
    tampered = df.copy()
    tampered.loc[40, "high"] = tampered.loc[40, "high"] * 3
    tampered.loc[40, "low"] = tampered.loc[40, "low"] * 0.3
    assert neutral_band(tampered).iloc[40] == pytest.approx(base)


def test_horizon_must_be_positive():
    with pytest.raises(ValueError, match="horizon_bars"):
        label_outcomes(_synthetic(30), horizon_bars=0)


def test_class_balance_reports_base_rates():
    out = label_outcomes(_synthetic(200), horizon_bars=4)
    bal = class_balance(out)
    assert bal["n"] > 0
    assert bal["up"] + bal["down"] + bal["neutral"] == bal["n"]
    assert 0.0 <= bal["majority_class_rate"] <= 1.0


def test_class_balance_handles_empty():
    out = label_outcomes(_synthetic(5), horizon_bars=4)
    out["outcome_known"] = False
    assert class_balance(out) == {"n": 0}


# ---- walk-forward --------------------------------------------------------

def test_splits_follow_the_frozen_18_6_3_protocol():
    s = walk_forward_splits(
        pd.Timestamp("2021-01-01", tz="UTC"),
        pd.Timestamp("2026-01-01", tz="UTC"),
    )
    assert len(s) > 0
    f = s[0]
    assert f.train_start == pd.Timestamp("2021-01-01", tz="UTC")
    assert f.train_end == pd.Timestamp("2022-07-01", tz="UTC")   # +18mo
    assert f.calib_end == pd.Timestamp("2023-01-01", tz="UTC")   # +6mo
    assert f.test_end == pd.Timestamp("2023-04-01", tz="UTC")    # +3mo


def test_splits_are_chronological_and_non_overlapping():
    for s in walk_forward_splits(
        pd.Timestamp("2021-01-01", tz="UTC"), pd.Timestamp("2026-01-01", tz="UTC")
    ):
        assert s.train_end <= s.calib_start
        assert s.calib_end <= s.test_start
        assert s.test_start < s.test_end
        s.assert_ordered()


def test_splits_roll_forward_by_the_test_window():
    s = walk_forward_splits(
        pd.Timestamp("2021-01-01", tz="UTC"), pd.Timestamp("2026-01-01", tz="UTC")
    )
    assert (s[1].train_start - s[0].train_start).days in (89, 90, 91, 92)


def test_no_split_extends_past_the_data_end():
    end = pd.Timestamp("2025-01-01", tz="UTC")
    for s in walk_forward_splits(pd.Timestamp("2021-01-01", tz="UTC"), end):
        assert s.test_end <= end


def test_insufficient_history_yields_no_splits():
    s = walk_forward_splits(
        pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2025-06-01", tz="UTC")
    )
    assert s == []


def test_end_before_start_raises():
    with pytest.raises(ValueError, match="end must be after start"):
        walk_forward_splits(
            pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2025-01-01", tz="UTC")
        )


def test_slice_window_is_half_open():
    df = _synthetic(100)
    a = slice_window(df, df["open_time"].iloc[0], df["open_time"].iloc[10])
    b = slice_window(df, df["open_time"].iloc[10], df["open_time"].iloc[20])
    assert len(a) == 10 and len(b) == 10
    assert set(a["open_time"]).isdisjoint(set(b["open_time"]))


def test_horizon_atr_exceeds_base_interval_atr():
    """
    The spec wants ATR of HORIZON-period candles. A 4-bar horizon ATR must be
    materially larger than the 1-bar ATR, or the band's ATR term never binds.
    """
    n = 400
    t = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    rng = np.random.default_rng(7)
    close = pd.Series(50_000 + np.cumsum(rng.normal(0, 120, n)))
    df = pd.DataFrame({
        "open_time": t, "open": close,
        "high": close + rng.uniform(20, 90, n),
        "low": close - rng.uniform(20, 90, n),
        "close": close, "volume": 10.0, "taker_buy_base": 5.0,
    })
    base = horizon_atr(df, horizon_bars=1).dropna()
    wide = horizon_atr(df, horizon_bars=4).dropna()
    assert wide.mean() > base.mean() * 1.3


def test_horizon_band_binds_more_often_than_base_band():
    n = 400
    t = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    rng = np.random.default_rng(11)
    close = pd.Series(50_000 + np.cumsum(rng.normal(0, 150, n)))
    df = pd.DataFrame({
        "open_time": t, "open": close,
        "high": close + rng.uniform(40, 160, n),
        "low": close - rng.uniform(40, 160, n),
        "close": close, "volume": 10.0, "taker_buy_base": 5.0,
    })
    at_floor_1 = (neutral_band(df, horizon_bars=1).round(10) <= BAND_FLOOR).mean()
    at_floor_4 = (neutral_band(df, horizon_bars=4).round(10) <= BAND_FLOOR).mean()
    assert at_floor_4 < at_floor_1


def test_horizon_atr_does_not_leak_future_bars():
    """Tampering with a later bar must not change an earlier band value."""
    n = 300
    t = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(np.linspace(40_000, 45_000, n))
    df = pd.DataFrame({
        "open_time": t, "open": close, "high": close * 1.01,
        "low": close * 0.99, "close": close, "volume": 10.0,
        "taker_buy_base": 5.0,
    })
    before = neutral_band(df, horizon_bars=4).iloc[150]
    tampered = df.copy()
    tampered.loc[200:, "high"] *= 5
    tampered.loc[200:, "low"] *= 0.2
    assert neutral_band(tampered, horizon_bars=4).iloc[150] == pytest.approx(before)


def test_later_vintage_header_names_are_aliased():
    """
    2025+ archive files ship a header using count / taker_buy_volume /
    taker_buy_quote_volume. Those must map onto the canonical names, or CVD
    silently disappears.
    """
    header = ("open_time,open,high,low,close,volume,close_time,quote_volume,"
              "count,taker_buy_volume,taker_buy_quote_volume,ignore\n")
    df = parse_kline_csv(header + REAL_ROWS, symbol="BTCUSDT", interval="1h")
    assert len(df) == 3
    assert df["taker_buy_base"].iloc[0] == pytest.approx(35.160503)
    assert df["trades"].iloc[0] == 171
    assert df["cvd_delta"].iloc[0] == pytest.approx(23.139997)
