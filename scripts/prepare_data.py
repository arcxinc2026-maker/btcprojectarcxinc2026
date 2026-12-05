"""
Turn downloaded Binance archive zips into the frames the research uses.

Input layout (monthly zips from data.binance.vision):

    <raw>/spot1h_BTCUSDT-1h-YYYY-MM.zip
    <raw>/fut1h_BTCUSDT-1h-YYYY-MM.zip
    <raw>/spot1m_BTCUSDT-1m-YYYY-MM.zip
    <raw>/fund_BTCUSDT-fundingRate-YYYY-MM.zip

Output: pickled DataFrames plus a JSON coverage report. Pickle rather than
parquet only because no parquet engine is installed in this environment; the
format is an implementation detail and nothing depends on it.

Every gap found is reported and left as a gap. Nothing is interpolated.

Usage:
    PYTHONPATH=src python scripts/prepare_data.py --raw DIR --out DIR
"""
from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

import pandas as pd

from btcintel.history.klines import coverage, parse_kline_csv

DATASETS = {
    "spot_1h": ("spot1h_", "1h"),
    "fut_1h": ("fut1h_", "1h"),
    "spot_1m": ("spot1m_", "1m"),
}

#: 1m data is only needed for execution pricing, so keep it narrow.
MINUTE_COLUMNS = ["open_time", "open", "high", "low", "close", "volume"]


def read_zip_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        return z.read(name).decode("utf-8")


def load_dataset(raw: Path, prefix: str, interval: str, slim: bool) -> pd.DataFrame:
    files = sorted(raw.glob(f"{prefix}*.zip"))
    if not files:
        raise FileNotFoundError(f"no {prefix}*.zip under {raw}")
    frames = []
    for f in files:
        df = parse_kline_csv(read_zip_text(f), symbol="BTCUSDT", interval=interval)
        if slim:
            df = df[MINUTE_COLUMNS]
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out = (
        out.sort_values("open_time")
        .drop_duplicates("open_time", keep="last")
        .reset_index(drop=True)
    )
    if not slim:
        out["cvd_cumulative"] = out["cvd_delta"].cumsum()
    return out


def load_funding(raw: Path) -> pd.DataFrame:
    """Funding history. Schema is (calc_time, symbol, last_funding_rate)."""
    files = sorted(raw.glob("fund_*.zip"))
    rows = []
    for f in files:
        text = read_zip_text(f)
        for line in text.strip().split("\n"):
            parts = line.split(",")
            if len(parts) < 3 or not parts[0].strip().isdigit():
                continue  # header or malformed
            rows.append((int(parts[0]), parts[1], float(parts[2])))
    if not rows:
        return pd.DataFrame(columns=["funding_time", "symbol", "funding_rate"])
    df = pd.DataFrame(rows, columns=["calc_time", "symbol", "funding_rate"])
    unit = "us" if df["calc_time"].gt(1e14).any() else "ms"
    df["funding_time"] = pd.to_datetime(df["calc_time"], unit=unit, utc=True)
    df = (
        df.drop(columns=["calc_time"])
        .sort_values("funding_time")
        .drop_duplicates("funding_time", keep="last")
        .reset_index(drop=True)
    )
    # Binance perpetual funding settles every 8 hours.
    df["funding_interval_hours"] = 8
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    report: dict = {}
    for name, (prefix, interval) in DATASETS.items():
        slim = name.endswith("_1m")
        df = load_dataset(args.raw, prefix, interval, slim=slim)
        df.to_pickle(args.out / f"{name}.pkl")
        if slim:
            gaps = df["open_time"].diff().dropna()
            step = pd.Timedelta(minutes=1)
            report[name] = {
                "rows": len(df),
                "start_utc": df["open_time"].iloc[0].isoformat(),
                "end_utc": df["open_time"].iloc[-1].isoformat(),
                "gap_count": int((gaps > step).sum()),
                "missing_rows": int(
                    (df["open_time"].iloc[-1] - df["open_time"].iloc[0]) / step
                )
                + 1
                - len(df),
            }
        else:
            report[name] = coverage(df, symbol="BTCUSDT", interval=interval).as_dict()
        print(f"{name}: {report[name]}")

    fund = load_funding(args.raw)
    fund.to_pickle(args.out / "funding.pkl")
    report["funding"] = {
        "rows": len(fund),
        "start_utc": fund["funding_time"].iloc[0].isoformat() if len(fund) else None,
        "end_utc": fund["funding_time"].iloc[-1].isoformat() if len(fund) else None,
        "interval_hours": 8,
    }
    print(f"funding: {report['funding']}")

    (args.out / "coverage_report.json").write_text(json.dumps(report, indent=2))
    print(f"\nwrote {args.out}/coverage_report.json")


if __name__ == "__main__":
    main()
