"""
Trade execution simulation, per BACKTEST_SPEC.md §3.

Entry is the open of the first 1-minute candle beginning at least 60 seconds
after the signal bar closes. Exit is the open of the 1-minute candle at the
horizon. Costs are charged round-trip, and perpetual funding is reported
separately as an overlay so a spot-executed result is never silently
presented as a perp result.

No overlapping positions within a horizon: a signal arriving while a position
of the same horizon is open is skipped, and skips are counted.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

#: Minimum delay between signal close and entry, per spec.
EXECUTION_DELAY = pd.Timedelta(seconds=60)

#: Round-trip cost scenarios, in basis points.
COST_NORMAL_BPS = 25.0
COST_STRESSED_BPS = 40.0

#: Diagnostic sensitivity grid. 19 bps is the venue fee floor quoted by the
#: analytical partner (Fomo up to 5 bps/side + Hyperliquid base taker
#: 4.5 bps/side) before spread, slippage and funding. Qualification
#: thresholds are judged at 25 and 40 only; the rest are diagnostic.
COST_GRID_BPS = (0.0, 13.0, 19.0, 25.0, 40.0)


@dataclass
class Fill:
    time: pd.Timestamp
    price: float


class MinutePricer:
    """
    Execution prices from the 1-minute series.

    Lookup is a right-side searchsorted on a sorted array of minute opens, so
    a requested time always resolves to the first minute bar at or after it.
    Gaps in the minute series simply push the fill later, which is the honest
    behaviour: there was no price to trade at.
    """

    def __init__(self, minute: pd.DataFrame, max_slip: pd.Timedelta = pd.Timedelta(minutes=30)):
        m = minute.sort_values("open_time").reset_index(drop=True)
        # Strip the timezone for comparison: tz-aware Series convert to an
        # object array of Timestamps, which searchsorted cannot order.
        self._tz = m["open_time"].dt.tz
        self._times = m["open_time"].dt.tz_localize(None).to_numpy(dtype="datetime64[ns]")
        self._opens = m["open"].to_numpy(dtype=float)
        self.max_slip = max_slip

    def fill_at_or_after(self, when: pd.Timestamp) -> Fill | None:
        key = np.datetime64(when.tz_localize(None) if when.tzinfo else when)
        i = np.searchsorted(self._times, key, side="left")
        if i >= len(self._times):
            return None
        t = pd.Timestamp(self._times[i]).tz_localize(self._tz)
        if t - when > self.max_slip:
            return None  # data gap too wide to claim a realistic fill
        return Fill(time=t, price=float(self._opens[i]))


class FundingBook:
    """Cumulative perpetual funding paid between two timestamps."""

    def __init__(self, funding: pd.DataFrame):
        f = funding.sort_values("funding_time").reset_index(drop=True)
        self._times = f["funding_time"].dt.tz_localize(None).to_numpy(dtype="datetime64[ns]")
        self._rates = f["funding_rate"].to_numpy(dtype=float)

    def cost(self, start: pd.Timestamp, end: pd.Timestamp, side: int) -> float:
        """
        Funding paid as a fraction of notional over [start, end).

        A long pays positive funding; a short receives it. Returns a cost, so
        a negative number means funding was earned.
        """
        a = np.datetime64(start.tz_localize(None) if start.tzinfo else start)
        b = np.datetime64(end.tz_localize(None) if end.tzinfo else end)
        lo = np.searchsorted(self._times, a, side="left")
        hi = np.searchsorted(self._times, b, side="left")
        if hi <= lo:
            return 0.0
        return float(self._rates[lo:hi].sum()) * side


def simulate(
    signals: pd.Series,
    bars: pd.DataFrame,
    pricer: MinutePricer,
    horizon_bars: int,
    bar_seconds: int = 3600,
    funding: FundingBook | None = None,
    window_end: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """
    Turn a signal series into a trade ledger.

    `signals` is indexed like `bars`; a non-zero value at row i means a
    position is taken after bar i closes. Returns one row per executed trade,
    with gross and net returns at both cost scenarios.
    """
    bar_len = pd.Timedelta(seconds=bar_seconds)
    horizon = bar_len * horizon_bars
    open_times = bars["open_time"].to_numpy()

    trades = []
    skipped_overlap = 0
    skipped_nofill = 0
    skipped_boundary = 0
    busy_until: pd.Timestamp | None = None

    nz = np.flatnonzero(signals.to_numpy() != 0)
    for i in nz:
        side = int(np.sign(signals.iloc[i]))
        bar_close = pd.Timestamp(open_times[i]) + bar_len
        entry_target = bar_close + EXECUTION_DELAY

        if busy_until is not None and entry_target < busy_until:
            skipped_overlap += 1
            continue

        entry = pricer.fill_at_or_after(entry_target)
        if entry is None:
            skipped_nofill += 1
            continue
        exit_ = pricer.fill_at_or_after(bar_close + horizon)
        if exit_ is None:
            skipped_nofill += 1
            continue
        # A trade may not settle past the end of its evaluation window; the
        # 60s entry delay and any fill slippage are included in this check.
        if window_end is not None and exit_.time > window_end:
            skipped_boundary += 1
            continue

        gross = side * (exit_.price / entry.price - 1.0)
        fund = (
            funding.cost(entry.time, exit_.time, side) if funding is not None else 0.0
        )
        trades.append(
            {
                "signal_time": bar_close,
                "side": side,
                "entry_time": entry.time,
                "entry_price": entry.price,
                "exit_time": exit_.time,
                "exit_price": exit_.price,
                "hold_hours": (exit_.time - entry.time).total_seconds() / 3600.0,
                "gross_return": gross,
                "funding_cost": fund,
                "net_return_normal": gross - COST_NORMAL_BPS / 10_000.0,
                "net_return_stressed": gross - COST_STRESSED_BPS / 10_000.0,
                "net_return_normal_perp": gross - COST_NORMAL_BPS / 10_000.0 - fund,
                **{f"net_bps_{int(c)}": gross - c / 10_000.0 for c in COST_GRID_BPS},
            }
        )
        busy_until = exit_.time

    ledger = pd.DataFrame(trades)
    ledger.attrs["skipped_overlap"] = skipped_overlap
    ledger.attrs["skipped_nofill"] = skipped_nofill
    ledger.attrs["skipped_boundary"] = skipped_boundary
    ledger.attrs["signals_raw"] = int(len(nz))
    return ledger


def buy_and_hold(
    pricer: MinutePricer,
    start: pd.Timestamp,
    end: pd.Timestamp,
    cost_bps: float = COST_NORMAL_BPS,
) -> dict | None:
    """
    A genuine passive benchmark: one entry, one exit, costs paid twice.

    This is the honest comparison for a directional strategy. The repeated
    always-long control pays round-trip costs on every bar and is a different
    question entirely.
    """
    entry = pricer.fill_at_or_after(start)
    exit_ = pricer.fill_at_or_after(end)
    if entry is None or exit_ is None or exit_.time <= entry.time:
        return None
    gross = exit_.price / entry.price - 1.0
    return {
        "entry_time": entry.time,
        "exit_time": exit_.time,
        "gross_return": gross,
        "net_return": gross - cost_bps / 10_000.0,
        "hold_days": (exit_.time - entry.time).total_seconds() / 86400.0,
    }


def block_from_elapsed(ledger: pd.DataFrame, days: float = 7.0) -> int:
    """
    Convert a dependence window in elapsed days into a trade count.

    Blocks defined as raw trade counts are not comparable across horizons,
    because a 1h strategy trades 24x as often as a 24h one. This expresses
    the block in time and derives the count from the ledger's own spacing.
    """
    if len(ledger) < 2:
        return 1
    spacing = ledger["entry_time"].diff().dropna().median()
    if pd.isna(spacing) or spacing.total_seconds() <= 0:
        return 1
    return max(1, int(round(pd.Timedelta(days=days) / spacing)))
