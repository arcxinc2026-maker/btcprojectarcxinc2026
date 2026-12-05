"""
Binance public archive kline loader, with historical CVD reconstruction.

Source: https://data.binance.vision — a static public dataset, verified
reachable from a US location on 2026-12-04 (the live Binance API is not; it
returns 451). History for BTCUSDT 1h begins 2017-08.

Verified schema (12 columns, no header row):

    0  open_time              epoch, ms or us (see note)
    1  open
    2  high
    3  low
    4  close
    5  volume                 base asset (BTC)
    6  close_time             epoch, ms or us
    7  quote_volume           quote asset (USDT)
    8  trades                 count
    9  taker_buy_base         base asset bought by the AGGRESSOR (BTC)
    10 taker_buy_quote        quote equivalent
    11 ignore

Column 9 is what makes historical CVD possible. Given total volume V and
taker-buy volume B for a candle, taker-sell volume is V − B, so

    cvd_delta = B − (V − B) = 2B − V

This is candle-resolution net taker flow, not tick-by-tick CVD. On 1m
candles the two are close for research purposes, but they are not identical
and the distinction is recorded on every row rather than glossed.

Timestamp note: Binance switched the archive's epoch fields from
milliseconds to microseconds in 2025. Files of both vintages exist, so the
unit is detected per row by magnitude instead of assumed.
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore",
]

NUMERIC = [
    "open", "high", "low", "close", "volume", "quote_volume",
    "taker_buy_base", "taker_buy_quote",
]

#: Header-bearing archive files (the later vintages) name three columns
#: differently from the canonical layout. Observed in the 2025+ files.
HEADER_ALIASES = {
    "count": "trades",
    "number_of_trades": "trades",
    "taker_buy_volume": "taker_buy_base",
    "taker_buy_base_asset_volume": "taker_buy_base",
    "taker_buy_quote_volume": "taker_buy_quote",
    "taker_buy_quote_asset_volume": "taker_buy_quote",
}

#: Epoch values above this are microseconds, not milliseconds.
#: 1e14 ms would be year 5138; 1e14 us is 1973. The split is unambiguous
#: for any timestamp this dataset contains.
_US_THRESHOLD = 1e14


class KlineSchemaError(ValueError):
    """Raised when a file does not match the verified archive schema."""


def _to_utc(series: pd.Series) -> pd.Series:
    """Convert an epoch column to UTC datetimes, detecting ms vs us."""
    s = pd.to_numeric(series, errors="coerce")
    unit = "us" if s.dropna().gt(_US_THRESHOLD).any() else "ms"
    return pd.to_datetime(s, unit=unit, utc=True)


def parse_kline_csv(text: str, *, symbol: str, interval: str) -> pd.DataFrame:
    """Parse raw archive CSV text into a validated, CVD-augmented frame."""
    # Newer archive files carry a header row; older ones do not.
    first = text.lstrip().split("\n", 1)[0]
    has_header = "open_time" in first.lower()

    # Validate the field count before parsing, so a short or reshaped file
    # fails loudly instead of being padded with silent NaN columns.
    sample = [ln for ln in text.strip().split("\n") if ln.strip()]
    if not sample:
        raise KlineSchemaError(f"{symbol} {interval}: file is empty")
    data_line = sample[1] if (has_header and len(sample) > 1) else sample[0]
    n_fields = len(data_line.split(","))
    if n_fields != len(COLUMNS):
        raise KlineSchemaError(
            f"{symbol} {interval}: expected {len(COLUMNS)} columns, "
            f"found {n_fields}; archive schema may have changed"
        )

    df = pd.read_csv(
        io.StringIO(text),
        header=0 if has_header else None,
        names=None if has_header else COLUMNS,
    )
    if has_header:
        df.columns = [HEADER_ALIASES.get(c, c) for c in
                      (str(c).strip().lower() for c in df.columns)]

    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise KlineSchemaError(
            f"{symbol} {interval}: missing columns {missing}; "
            f"got {list(df.columns)}"
        )

    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["trades"] = pd.to_numeric(df["trades"], errors="coerce").astype("Int64")

    df["open_time"] = _to_utc(df["open_time"])
    df["close_time"] = _to_utc(df["close_time"])

    df = df.dropna(subset=["open_time", "open", "high", "low", "close", "volume"])
    df = df.sort_values("open_time").drop_duplicates("open_time", keep="last")

    return augment(df, symbol=symbol, interval=interval)


def augment(df: pd.DataFrame, *, symbol: str, interval: str) -> pd.DataFrame:
    """Add reconstructed CVD and provenance columns."""
    out = df.copy()
    out["symbol"] = symbol
    out["interval"] = interval
    out["source"] = "binance_archive"

    vol = out["volume"]
    buy = out["taker_buy_base"]

    out["taker_sell_base"] = vol - buy
    # Net taker flow for the candle, in BTC.
    out["cvd_delta"] = 2.0 * buy - vol
    out["taker_buy_ratio"] = (buy / vol).where(vol > 0)
    out["cvd_cumulative"] = out["cvd_delta"].cumsum()

    # A taker-buy volume above total volume is impossible; flag rather than
    # silently carrying a corrupt row into the research.
    out["row_valid"] = (
        (vol >= 0)
        & (buy >= 0)
        & (buy <= vol * (1 + 1e-9))
        & out[["open", "high", "low", "close"]].notna().all(axis=1)
        & (out["high"] >= out["low"])
    )
    out["cvd_resolution"] = "candle"  # not tick-level; see module docstring
    return out


def load_zip(path: str | Path, *, symbol: str, interval: str) -> pd.DataFrame:
    """Load one monthly archive zip from disk."""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if not names:
            raise KlineSchemaError(f"{path}: no CSV inside archive")
        text = z.read(names[0]).decode("utf-8")
    return parse_kline_csv(text, symbol=symbol, interval=interval)


def load_directory(
    directory: str | Path, *, symbol: str, interval: str
) -> pd.DataFrame:
    """Load and concatenate every monthly zip in a directory, in time order."""
    d = Path(directory)
    files = sorted(d.glob(f"{symbol}-{interval}-*.zip"))
    if not files:
        raise FileNotFoundError(
            f"no {symbol}-{interval}-*.zip archives in {d}"
        )
    frames = [load_zip(f, symbol=symbol, interval=interval) for f in files]
    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values("open_time").drop_duplicates("open_time", keep="last")
    df = df.reset_index(drop=True)
    # Recompute the running total across the full concatenated range.
    df["cvd_cumulative"] = df["cvd_delta"].cumsum()
    return df


@dataclass(frozen=True)
class CoverageReport:
    """What the loaded history actually contains, gaps included."""

    symbol: str
    interval: str
    rows: int
    start: pd.Timestamp | None
    end: pd.Timestamp | None
    expected_rows: int
    missing_rows: int
    invalid_rows: int
    gap_count: int
    largest_gap: pd.Timedelta | None

    @property
    def completeness(self) -> float:
        return 0.0 if not self.expected_rows else self.rows / self.expected_rows

    def as_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "interval": self.interval,
            "rows": self.rows,
            "start_utc": self.start.isoformat() if self.start is not None else None,
            "end_utc": self.end.isoformat() if self.end is not None else None,
            "expected_rows": self.expected_rows,
            "missing_rows": self.missing_rows,
            "invalid_rows": self.invalid_rows,
            "gap_count": self.gap_count,
            "largest_gap": str(self.largest_gap) if self.largest_gap is not None else None,
            "completeness": round(self.completeness, 6),
        }


INTERVAL_SECONDS = {
    "1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800,
    "1h": 3600, "2h": 7200, "4h": 14400, "6h": 21600, "8h": 28800,
    "12h": 43200, "1d": 86400,
}


def coverage(df: pd.DataFrame, *, symbol: str, interval: str) -> CoverageReport:
    """Measure completeness of a loaded history. Gaps are reported, not filled."""
    if df.empty:
        return CoverageReport(symbol, interval, 0, None, None, 0, 0, 0, 0, None)

    step = pd.Timedelta(seconds=INTERVAL_SECONDS[interval])
    times = df["open_time"]
    start, end = times.iloc[0], times.iloc[-1]
    expected = int((end - start) / step) + 1

    deltas = times.diff().dropna()
    gaps = deltas[deltas > step]

    return CoverageReport(
        symbol=symbol,
        interval=interval,
        rows=len(df),
        start=start,
        end=end,
        expected_rows=expected,
        missing_rows=max(expected - len(df), 0),
        invalid_rows=int((~df["row_valid"]).sum()) if "row_valid" in df else 0,
        gap_count=int(len(gaps)),
        largest_gap=gaps.max() if len(gaps) else None,
    )
