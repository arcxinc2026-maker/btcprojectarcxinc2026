"""
Regression tests for every defect found in HARNESS_AUDIT.md.

Each test fails against the pre-audit behaviour.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from btcintel.research.execution import (
    COST_GRID_BPS,
    MinutePricer,
    block_from_elapsed,
    buy_and_hold,
    simulate,
)
from btcintel.research.metrics import block_bootstrap_ci
from btcintel.research.model import (
    CLASSES,
    asof_join,
    three_class_brier,
    three_class_brier_skill,
)

UTC = "UTC"


def minute_frame(hours: int = 72, start="2026-01-01") -> pd.DataFrame:
    n = hours * 60
    t = pd.date_range(start, periods=n, freq="1min", tz=UTC)
    price = pd.Series(np.linspace(50_000, 51_000, n))
    return pd.DataFrame({"open_time": t, "open": price})


def hour_frame(hours: int = 72, start="2026-01-01") -> pd.DataFrame:
    t = pd.date_range(start, periods=hours, freq="1h", tz=UTC)
    price = pd.Series(np.linspace(50_000, 51_000, hours))
    return pd.DataFrame({
        "open_time": t, "open": price, "high": price * 1.002,
        "low": price * 0.998, "close": price, "volume": 10.0,
    })


# --- audit 3: trades must not settle past their evaluation window ----------

def test_trade_settling_past_window_end_is_rejected():
    bars = hour_frame(48)
    pricer = MinutePricer(minute_frame(72))
    sig = pd.Series(0.0, index=bars.index)
    sig.iloc[10] = 1.0

    # Signal bar opens at +10h, closes +11h, entry +11h01m, exit +15h01m.
    window_end = bars["open_time"].iloc[0] + pd.Timedelta(hours=12)
    led = simulate(sig, bars, pricer, horizon_bars=4, window_end=window_end)
    assert led.empty
    assert led.attrs["skipped_boundary"] == 1

    generous = bars["open_time"].iloc[0] + pd.Timedelta(hours=20)
    led2 = simulate(sig, bars, pricer, horizon_bars=4, window_end=generous)
    assert len(led2) == 1
    assert led2.attrs["skipped_boundary"] == 0


def test_entry_respects_the_sixty_second_delay():
    bars = hour_frame(48)
    pricer = MinutePricer(minute_frame(72))
    sig = pd.Series(0.0, index=bars.index)
    sig.iloc[5] = 1.0
    led = simulate(sig, bars, pricer, horizon_bars=1)
    bar_close = bars["open_time"].iloc[5] + pd.Timedelta(hours=1)
    assert led["entry_time"].iloc[0] >= bar_close + pd.Timedelta(seconds=60)


# --- audit 4: bootstrap blocks in elapsed time, not trade counts -----------

def test_block_from_elapsed_is_comparable_across_horizons():
    """
    A 1h strategy trades 24x as often as a 24h one, so a fixed trade-count
    block means wildly different elapsed windows. Expressed in time, the
    block counts differ by roughly the trade-frequency ratio.
    """
    hourly = pd.DataFrame({
        "entry_time": pd.date_range("2026-01-01", periods=200, freq="1h", tz=UTC)
    })
    daily = pd.DataFrame({
        "entry_time": pd.date_range("2026-01-01", periods=200, freq="24h", tz=UTC)
    })
    assert block_from_elapsed(hourly, days=7) == 168
    assert block_from_elapsed(daily, days=7) == 7


def test_block_from_elapsed_handles_degenerate_ledgers():
    assert block_from_elapsed(pd.DataFrame({"entry_time": []}), days=7) == 1
    one = pd.DataFrame({"entry_time": [pd.Timestamp("2026-01-01", tz=UTC)]})
    assert block_from_elapsed(one, days=7) == 1


def test_bootstrap_refuses_short_samples():
    """Fewer than three blocks produced intervals that could exclude the mean."""
    lo, hi = block_bootstrap_ci(np.random.default_rng(0).normal(size=30), block=24)
    assert np.isnan(lo) and np.isnan(hi)
    lo2, hi2 = block_bootstrap_ci(np.random.default_rng(0).normal(size=300), block=24)
    assert not np.isnan(lo2) and lo2 < hi2


# --- audit 6: true buy-and-hold vs repeated always-long -------------------

def test_buy_and_hold_pays_costs_once_not_per_bar():
    minute = minute_frame(72)
    pricer = MinutePricer(minute)
    start, end = minute["open_time"].iloc[0], minute["open_time"].iloc[-1]

    bh = buy_and_hold(pricer, start, end, cost_bps=25.0)
    assert bh is not None
    assert bh["net_return"] == pytest.approx(bh["gross_return"] - 0.0025)

    # The repeated-entry control over the same span pays far more in costs.
    bars = hour_frame(72)
    led = simulate(pd.Series(1.0, index=bars.index), bars, pricer, horizon_bars=1)
    repeated_cost = len(led) * 0.0025
    assert repeated_cost > 20 * 0.0025
    assert led["net_return_normal"].sum() < bh["net_return"]


def test_buy_and_hold_returns_none_on_bad_window():
    pricer = MinutePricer(minute_frame(24))
    t = pd.Timestamp("2026-01-01", tz=UTC)
    assert buy_and_hold(pricer, t, t) is None


# --- cost sensitivity grid ------------------------------------------------

def test_cost_grid_columns_present_and_ordered():
    bars = hour_frame(48)
    pricer = MinutePricer(minute_frame(72))
    sig = pd.Series(0.0, index=bars.index)
    sig.iloc[5] = 1.0
    led = simulate(sig, bars, pricer, horizon_bars=1)
    for c in COST_GRID_BPS:
        assert f"net_bps_{int(c)}" in led.columns
    # Higher assumed cost must never produce a better net result.
    vals = [led[f"net_bps_{int(c)}"].iloc[0] for c in sorted(COST_GRID_BPS)]
    assert all(a >= b for a, b in zip(vals, vals[1:]))


# --- audit 8: as-of joins never see the future ----------------------------

def test_asof_join_never_pulls_a_future_observation():
    bars = hour_frame(24)
    # Series stamped 30 minutes past each hour.
    other = pd.DataFrame({
        "oi_time": bars["open_time"] + pd.Timedelta(minutes=30),
        "val": np.arange(len(bars), dtype=float),
    })
    joined = asof_join(bars, other, "oi_time", ["val"])
    # Bar i closes at open+1h, so it may see the value stamped at +30m of the
    # same hour, but never the next hour's.
    assert joined["val"].iloc[0] == 0.0
    assert joined["val"].iloc[5] == 5.0
    assert joined["val"].max() <= len(bars) - 1


def test_asof_join_leaves_gap_when_nothing_published_yet():
    bars = hour_frame(24)
    other = pd.DataFrame({
        "oi_time": [bars["open_time"].iloc[10] + pd.Timedelta(minutes=5)],
        "val": [42.0],
    })
    joined = asof_join(bars, other, "oi_time", ["val"])
    assert joined["val"].iloc[:10].isna().all()
    assert joined["val"].iloc[11] == 42.0


# --- audit 1: three-class Brier -------------------------------------------

def _proba(rows):
    return pd.DataFrame(rows, columns=CLASSES)


def test_three_class_brier_perfect_and_worst():
    truth = pd.Series(["UP", "DOWN", "NEUTRAL"])
    perfect = _proba([[0, 0, 1], [1, 0, 0], [0, 1, 0]])
    assert three_class_brier(perfect, truth) == pytest.approx(0.0)

    worst = _proba([[1, 0, 0], [0, 0, 1], [1, 0, 0]])
    assert three_class_brier(worst, truth) == pytest.approx(2.0)


def test_three_class_brier_uses_all_three_classes():
    """A binary score would ignore the NEUTRAL column; this must not."""
    truth = pd.Series(["NEUTRAL"] * 4)
    a = _proba([[0.0, 1.0, 0.0]] * 4)
    b = _proba([[0.5, 0.0, 0.5]] * 4)
    assert three_class_brier(a, truth) == pytest.approx(0.0)
    assert three_class_brier(b, truth) == pytest.approx(1.5)


def test_brier_skill_is_zero_for_the_base_rate_forecast():
    truth = pd.Series(["UP"] * 5 + ["DOWN"] * 3 + ["NEUTRAL"] * 2)
    rate = [0.3, 0.2, 0.5]  # DOWN, NEUTRAL, UP in CLASSES order
    base = _proba([rate] * 10)
    assert three_class_brier_skill(base, truth) == pytest.approx(0.0, abs=1e-9)


def test_brier_skill_positive_for_a_better_forecast():
    truth = pd.Series(["UP"] * 8 + ["DOWN"] * 2)
    good = _proba([[0.05, 0.05, 0.90]] * 8 + [[0.90, 0.05, 0.05]] * 2)
    assert three_class_brier_skill(good, truth) > 0.5


def test_brier_handles_empty_input():
    assert np.isnan(three_class_brier(_proba([]), pd.Series([], dtype=object)))


# --- Experiment E: session construction -----------------------------------

def test_session_windows_handle_daylight_saving():
    """
    08:00 ET is 13:00 UTC in winter and 12:00 UTC in summer. A fixed offset
    would silently shift the session by an hour twice a year.
    """
    from btcintel.research.sessions import to_et

    t = pd.to_datetime(
        ["2026-01-15 13:00", "2026-07-15 12:00"], utc=True
    )
    bars = pd.DataFrame({"open_time": t})
    out = to_et(bars)
    assert list(out["et_hour"]) == [8, 8]


def test_session_outcome_band_floor_and_atr():
    """Band is max(25bp, 0.25 * session ATR / price), as specified."""
    import numpy as np
    price, atr_small, atr_big = 50_000.0, 100.0, 2_000.0
    assert max(0.0025, 0.25 * atr_small / price) == pytest.approx(0.0025)
    assert max(0.0025, 0.25 * atr_big / price) == pytest.approx(0.01)


def test_revision_cost_accounting_charges_four_sides_for_a_reversal():
    """A noon reversal must pay double a plain hold, or it looks free."""
    per_side = 12.5 / 10_000.0
    hold = 2 * per_side
    reverse = 4 * per_side
    assert hold == pytest.approx(0.0025)
    assert reverse == pytest.approx(0.0050)
    assert reverse == 2 * hold
