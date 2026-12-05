"""
Strategy families for Experiment A, declared before any result is seen.

Each family exposes a small number of fixed configurations. The configurations
are declared here, in code, and counted — the total is reported alongside
results so the multiple-comparisons burden is visible rather than implicit.

A signal is +1 (long), -1 (short) or 0 (stand aside), produced at the close of
a bar from features that are already lagged.

No family is privileged. ICT sits alongside the rest and is evaluated on the
same terms.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

Signal = pd.Series


@dataclass(frozen=True)
class StrategyConfig:
    family: str
    name: str
    fn: Callable[[pd.DataFrame], Signal]

    def generate(self, f: pd.DataFrame) -> Signal:
        s = self.fn(f).fillna(0.0)
        return s.clip(-1, 1).astype(float)


# ---------------------------------------------------------------- trend ----

def _trend_sma(f: pd.DataFrame, n: int) -> Signal:
    above = f[f"above_sma_{n}"]
    return np.sign(above - 0.5)


# ------------------------------------------------------------- momentum ----

def _momentum(f: pd.DataFrame, n: int, thresh: float) -> Signal:
    r = f[f"roc_{n}"]
    return pd.Series(
        np.where(r > thresh, 1.0, np.where(r < -thresh, -1.0, 0.0)), index=f.index
    )


# -------------------------------------------------------- mean reversion ----

def _vwap_reversion(f: pd.DataFrame, n: int, k: float) -> Signal:
    dev = f[f"vwap_dev_{n}"]
    band = k * f["atr_pct"]
    return pd.Series(
        np.where(dev < -band, 1.0, np.where(dev > band, -1.0, 0.0)), index=f.index
    )


# ------------------------------------------------------------ volatility ----

def _vol_expansion_breakout(f: pd.DataFrame, n: int, ratio: float) -> Signal:
    expanding = f["atr_ratio"] > ratio
    up = f["close"].shift(1) > f[f"hh_{n}"].shift(1)
    dn = f["close"].shift(1) < f[f"ll_{n}"].shift(1)
    return pd.Series(
        np.where(expanding & up, 1.0, np.where(expanding & dn, -1.0, 0.0)),
        index=f.index,
    )


# ------------------------------------------------------- ICT / structure ----

def _ict_sweep_displacement(f: pd.DataFrame, require_bos: bool) -> Signal:
    """
    Sweep of a confirmed swing, then displacement back the other way.

    Long: liquidity taken below a swing low, then an up-displacement bar
    (and, optionally, a break of structure upward). Short is the mirror.
    """
    long_ = (f["swept_low"] > 0) & (f["displacement_up"] > 0)
    short = (f["swept_high"] > 0) & (f["displacement_down"] > 0)
    if require_bos:
        long_ = long_ & (f["bos_up"] > 0)
        short = short & (f["bos_down"] > 0)
    return pd.Series(
        np.where(long_, 1.0, np.where(short, -1.0, 0.0)), index=f.index
    )


# ------------------------------------------------------- trend continuation ----

def _breakout_continuation(f: pd.DataFrame, n: int) -> Signal:
    up = f["close"].shift(1) > f[f"hh_{n}"].shift(1)
    dn = f["close"].shift(1) < f[f"ll_{n}"].shift(1)
    return pd.Series(np.where(up, 1.0, np.where(dn, -1.0, 0.0)), index=f.index)


# ----------------------------------------------------------- session ----

def _session_bias(f: pd.DataFrame, hours: tuple[int, ...]) -> Signal:
    """
    Long only during the stated UTC hours, flat otherwise.

    Deliberately crude: it exists to test whether a time-of-day effect
    survives costs at all, not to be a good strategy.
    """
    inside = f["hour_utc"].isin(hours)
    return pd.Series(np.where(inside, 1.0, 0.0), index=f.index)


#: Declared up front. Changing this list changes the multiple-comparison
#: count, which is reported with every result.
STRATEGIES: list[StrategyConfig] = [
    StrategyConfig("trend", "sma24", lambda f: _trend_sma(f, 24)),
    StrategyConfig("trend", "sma96", lambda f: _trend_sma(f, 96)),
    StrategyConfig("momentum", "roc6_0.5pct", lambda f: _momentum(f, 6, 0.005)),
    StrategyConfig("momentum", "roc24_2pct", lambda f: _momentum(f, 24, 0.02)),
    StrategyConfig("mean_reversion", "vwap24_1atr",
                   lambda f: _vwap_reversion(f, 24, 1.0)),
    StrategyConfig("mean_reversion", "vwap96_2atr",
                   lambda f: _vwap_reversion(f, 96, 2.0)),
    StrategyConfig("volatility", "expansion24_1.2",
                   lambda f: _vol_expansion_breakout(f, 24, 1.2)),
    StrategyConfig("volatility", "expansion96_1.5",
                   lambda f: _vol_expansion_breakout(f, 96, 1.5)),
    StrategyConfig("ict", "sweep_displacement",
                   lambda f: _ict_sweep_displacement(f, require_bos=False)),
    StrategyConfig("ict", "sweep_displacement_bos",
                   lambda f: _ict_sweep_displacement(f, require_bos=True)),
    StrategyConfig("continuation", "breakout24",
                   lambda f: _breakout_continuation(f, 24)),
    StrategyConfig("continuation", "breakout96",
                   lambda f: _breakout_continuation(f, 96)),
    StrategyConfig("session", "us_morning_long",
                   lambda f: _session_bias(f, (13, 14, 15, 16))),
    StrategyConfig("session", "asia_long",
                   lambda f: _session_bias(f, (0, 1, 2, 3))),
]


#: Vote thresholds evaluated for the combined model. 0.5 was declared first
#: and proved degenerate (it fired once in six years, because agreement among
#: fourteen heterogeneous rules is almost never that strong). 0.2 was added
#: afterwards to make the combined model testable at all. This is a post-hoc
#: configuration change and is disclosed as one; it was made because the
#: original produced no sample, not because its returns disappointed.
COMBINED_THRESHOLDS = (0.5, 0.2)


def combined_vote(f: pd.DataFrame, configs: list[StrategyConfig] | None = None,
                  threshold: float = 0.5) -> Signal:
    """
    Equal-weight vote across all declared strategies.

    This is the "combined forecasting model" tested separately from the
    individual families. It is an unweighted average by design: fitting
    weights here would require a selection step this experiment does not
    have, and would import look-ahead through the back door.
    """
    cfgs = configs or STRATEGIES
    votes = pd.concat([c.generate(f) for c in cfgs], axis=1)
    mean = votes.mean(axis=1)
    return pd.Series(
        np.where(mean > threshold, 1.0, np.where(mean < -threshold, -1.0, 0.0)),
        index=f.index,
    )
