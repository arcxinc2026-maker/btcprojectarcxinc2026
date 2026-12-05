"""
Build the open-interest series from Binance daily futures `metrics` archives.

Those files are published on a 5-minute grid with the schema:

    create_time, symbol, sum_open_interest, sum_open_interest_value,
    count_toptrader_long_short_ratio, sum_toptrader_long_short_ratio,
    count_long_short_ratio, sum_taker_long_short_vol_ratio

`sum_open_interest` is BTC-denominated; `sum_open_interest_value` is USD.
Both are kept and never summed with each other.

Gaps are reported, not filled.

Usage:
    PYTHONPATH=src python scripts/prepare_oi.py --raw DIR --out DIR
"""
from __future__ import annotations

import argparse
import io
import json
import zipfile
from pathlib import Path

import pandas as pd

WANTED = ["sum_open_interest", "sum_open_interest_value"]
OPTIONAL = [
    "count_toptrader_long_short_ratio",
    "sum_toptrader_long_short_ratio",
    "count_long_short_ratio",
    "sum_taker_long_short_vol_ratio",
]


def read_one(path: Path) -> pd.DataFrame | None:
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if not names:
            return None
        text = z.read(names[0]).decode("utf-8")
    if not text.strip():
        return None

    df = pd.read_csv(io.StringIO(text))
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "create_time" not in df.columns:
        return None

    # create_time is a datetime string in these files, but accept epochs too.
    ct = df["create_time"]
    if pd.api.types.is_numeric_dtype(ct):
        unit = "us" if ct.gt(1e14).any() else "ms"
        df["oi_time"] = pd.to_datetime(ct, unit=unit, utc=True)
    else:
        df["oi_time"] = pd.to_datetime(ct, utc=True, errors="coerce")

    keep = ["oi_time"] + [c for c in WANTED + OPTIONAL if c in df.columns]
    df = df[keep].dropna(subset=["oi_time"])
    for c in keep[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    files = sorted(args.raw.glob("oi_*.zip"))
    if not files:
        raise FileNotFoundError(f"no oi_*.zip in {args.raw}")

    frames, unreadable = [], []
    for f in files:
        try:
            d = read_one(f)
        except Exception as e:
            unreadable.append(f"{f.name}: {type(e).__name__}")
            continue
        if d is None or d.empty:
            unreadable.append(f.name)
            continue
        frames.append(d)

    oi = pd.concat(frames, ignore_index=True)
    oi = (
        oi.sort_values("oi_time")
        .drop_duplicates("oi_time", keep="last")
        .reset_index(drop=True)
    )
    oi.to_pickle(args.out / "open_interest.pkl")

    step = pd.Timedelta(minutes=5)
    deltas = oi["oi_time"].diff().dropna()
    gaps = deltas[deltas > step]
    expected = int((oi["oi_time"].iloc[-1] - oi["oi_time"].iloc[0]) / step) + 1

    report = {
        "files_read": len(frames),
        "files_unreadable": len(unreadable),
        "unreadable_sample": unreadable[:10],
        "rows": int(len(oi)),
        "start_utc": oi["oi_time"].iloc[0].isoformat(),
        "end_utc": oi["oi_time"].iloc[-1].isoformat(),
        "expected_rows": expected,
        "missing_rows": int(expected - len(oi)),
        "completeness": round(len(oi) / expected, 6),
        "gap_count": int(len(gaps)),
        "largest_gap": str(gaps.max()) if len(gaps) else None,
        "columns": [c for c in oi.columns],
    }
    (args.out / "oi_coverage.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
