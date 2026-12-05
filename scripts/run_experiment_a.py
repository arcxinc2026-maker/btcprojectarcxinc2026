"""
Experiment A — OHLCV and derived structure only.

Runs every declared strategy family, plus the combined vote, plus naive
baselines, across the 1h / 4h / 24h horizons, on walk-forward test windows
only. Reports the full metric set and a GO / NO-GO / INCONCLUSIVE verdict per
horizon.

Nothing here is fitted. Every configuration is declared in advance in
strategies.py, and the configuration count is reported so the
multiple-comparisons burden is explicit.

Usage:
    PYTHONPATH=src python scripts/run_experiment_a.py --data DIR --out DIR
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from btcintel.history.labels import label_outcomes, slice_window, walk_forward_splits
from btcintel.research.execution import FundingBook, MinutePricer, simulate
from btcintel.research.features import build_features
from btcintel.research.metrics import (
    brier_score,
    brier_skill_score,
    calibration_table,
    summarize,
    verdict,
)
from btcintel.research.strategies import (
    COMBINED_THRESHOLDS,
    STRATEGIES,
    combined_vote,
)

HORIZONS = {"1h": 1, "4h": 4, "24h": 24}
MIN_TRADES = {"1h": 500, "4h": 300, "24h": 150}

#: Spec amendment 1.3 — purge observations whose outcome window crosses a
#: window boundary, plus a 24h embargo.
EMBARGO = pd.Timedelta(hours=24)


def naive_signals(f: pd.DataFrame, bars: pd.DataFrame) -> dict[str, pd.Series]:
    """Baselines every strategy must beat to be interesting."""
    idx = f.index
    rng = np.random.default_rng(4242)
    prev_ret = bars["close"].pct_change().shift(1)
    return {
        "baseline_always_long": pd.Series(1.0, index=idx),
        "baseline_always_short": pd.Series(-1.0, index=idx),
        "baseline_random": pd.Series(rng.choice([-1.0, 1.0], size=len(idx)), index=idx),
        "baseline_persistence": pd.Series(np.sign(prev_ret).fillna(0.0).to_numpy(),
                                          index=idx),
    }


def restrict_to_folds(
    signals: pd.Series, bars: pd.DataFrame, splits, horizon_bars: int
) -> tuple[pd.Series, list[tuple[int, pd.Timestamp, pd.Timestamp]]]:
    """
    Zero out every signal outside a walk-forward test window.

    Signals whose outcome window would reach past the end of their test
    window are purged, and a 24h embargo is applied at the start of each
    window so a position cannot be inherited across the boundary.
    """
    horizon = pd.Timedelta(hours=horizon_bars)
    keep = pd.Series(False, index=signals.index)
    spans = []
    t = bars["open_time"]
    for s in splits:
        start = s.test_start + EMBARGO
        end = s.test_end - horizon          # purge overlapping outcomes
        if end <= start:
            continue
        keep |= (t >= start) & (t < end)
        spans.append((s.index, start, end))
    return signals.where(keep, 0.0), spans


def fold_breakdown(ledger: pd.DataFrame, spans) -> dict:
    """Per-fold net result, and the share of folds that were profitable."""
    if ledger.empty:
        return {"folds": [], "profitable_fold_rate": float("nan")}
    rows = []
    for idx, start, end in spans:
        m = (ledger["signal_time"] >= start) & (ledger["signal_time"] < end)
        sub = ledger[m]
        if sub.empty:
            continue
        rows.append(
            {
                "fold": idx,
                "start": start.date().isoformat(),
                "end": end.date().isoformat(),
                "trades": int(len(sub)),
                "net_bps": float(sub["net_return_normal"].mean() * 10_000),
                "total_net": float(sub["net_return_normal"].sum()),
            }
        )
    if not rows:
        return {"folds": [], "profitable_fold_rate": float("nan")}
    rate = float(np.mean([r["total_net"] > 0 for r in rows]))
    return {"folds": rows, "profitable_fold_rate": rate}


def regime_breakdown(ledger: pd.DataFrame, bars: pd.DataFrame, f: pd.DataFrame) -> dict:
    """Split results by trailing volatility and trend regime at signal time."""
    if ledger.empty:
        return {}
    ref = f.set_index("open_time")
    atr_pct = ref["atr_pct"]
    above = ref["above_sma_96"]
    sig_time = ledger["signal_time"] - pd.Timedelta(hours=1)  # bar open time

    vol = atr_pct.reindex(sig_time).to_numpy()
    trend = above.reindex(sig_time).to_numpy()
    med = np.nanmedian(vol)

    out = {}
    for name, mask in (
        ("high_volatility", vol > med),
        ("low_volatility", vol <= med),
        ("uptrend", trend == 1.0),
        ("downtrend", trend == 0.0),
    ):
        mask = np.asarray(mask, dtype=bool) & ~pd.isna(vol)
        sub = ledger[mask]
        out[name] = {
            "trades": int(len(sub)),
            "net_bps": float(sub["net_return_normal"].mean() * 10_000) if len(sub) else float("nan"),
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    bars = pd.read_pickle(args.data / "spot_1h.pkl").reset_index(drop=True)
    minute = pd.read_pickle(args.data / "spot_1m.pkl")
    funding = pd.read_pickle(args.data / "funding.pkl")

    pricer = MinutePricer(minute)
    book = FundingBook(funding)
    f = build_features(bars)

    splits = walk_forward_splits(
        bars["open_time"].iloc[0].normalize(),
        bars["open_time"].iloc[-1].normalize(),
    )
    print(f"walk-forward folds: {len(splits)}")

    strategy_signals = {f"{c.family}/{c.name}": c.generate(f) for c in STRATEGIES}
    for th in COMBINED_THRESHOLDS:
        strategy_signals[f"combined/equal_vote_{th}"] = combined_vote(f, threshold=th)
    strategy_signals.update(naive_signals(f, bars))

    config_count = len(STRATEGIES) + len(COMBINED_THRESHOLDS)
    results: dict = {
        "generated_utc": pd.Timestamp.now('UTC').isoformat(),
        "experiment": "A (OHLCV + derived structure)",
        "research_venue": "Binance BTCUSDT spot",
        "execution_venue": "Binance BTCUSDT spot 1m opens",
        "note": (
            "Binance-based results. NOT validated Hyperliquid profitability. "
            "Funding is reported as a perp overlay only."
        ),
        "bars": int(len(bars)),
        "period": [bars["open_time"].iloc[0].isoformat(),
                   bars["open_time"].iloc[-1].isoformat()],
        "walk_forward_folds": len(splits),
        "declared_configurations": config_count,
        "evaluations": config_count * len(HORIZONS),
        "horizons": {},
    }

    for hname, hbars in HORIZONS.items():
        print(f"\n=== horizon {hname} ===")
        labelled = label_outcomes(bars, horizon_bars=hbars)
        outcome_up = (labelled["outcome"] == "UP").to_numpy()

        hres = {"min_trades_required": MIN_TRADES[hname], "strategies": {}}
        for sname, sig in strategy_signals.items():
            restricted, spans = restrict_to_folds(sig, bars, splits, hbars)
            if (restricted != 0).sum() == 0:
                hres["strategies"][sname] = {"trades": 0, "note": "no signals in folds"}
                continue

            ledger = simulate(restricted, bars, pricer, hbars, funding=book)
            if ledger.empty:
                hres["strategies"][sname] = {"trades": 0, "note": "no fills"}
                continue

            s_norm = summarize(ledger, "net_return_normal", block=hbars)
            s_str = summarize(ledger, "net_return_stressed", block=hbars)
            s_perp = summarize(ledger, "net_return_normal_perp", block=hbars)
            folds = fold_breakdown(ledger, spans)

            # Experimental directional score, NOT a calibrated probability.
            prob_up = ((restricted.to_numpy() + 1) / 2)[: len(outcome_up)]
            mask = (restricted.to_numpy() != 0)[: len(outcome_up)] & labelled[
                "outcome_known"
            ].to_numpy()
            bs = brier_score(prob_up[mask], outcome_up[mask])
            bss = brier_skill_score(prob_up[mask], outcome_up[mask])

            v, reasons = verdict(
                s_norm, s_str, MIN_TRADES[hname], folds["profitable_fold_rate"]
            )
            hres["strategies"][sname] = {
                "verdict": v,
                "failed": reasons,
                "normal_costs": s_norm,
                "stressed_costs": s_str,
                "perp_with_funding": {
                    "net_profit_factor": s_perp["net_profit_factor"],
                    "net_expectancy_bps": s_perp["net_expectancy_bps"],
                },
                "signals_raw": ledger.attrs["signals_raw"],
                "skipped_overlap": ledger.attrs["skipped_overlap"],
                "skipped_nofill": ledger.attrs["skipped_nofill"],
                "brier_score_experimental": bs,
                "brier_skill_score_experimental": bss,
                "profitable_fold_rate": folds["profitable_fold_rate"],
                "folds": folds["folds"],
                "regimes": regime_breakdown(ledger, bars, f),
            }
            print(
                f"  {sname:34} {v:13} n={s_norm['trades']:5} "
                f"PF={s_norm['net_profit_factor']:.3f} "
                f"exp={s_norm['net_expectancy_bps']:+7.2f}bps "
                f"CIlo={s_norm['ci95_low_bps']:+7.2f}bps"
            )

        strategies_only = {
            k: v for k, v in hres["strategies"].items()
            if not k.startswith("baseline_") and v.get("verdict")
        }
        gos = [k for k, v in strategies_only.items() if v["verdict"] == "GO"]
        hres["horizon_verdict"] = (
            "GO" if gos else
            "INCONCLUSIVE"
            if all(v["verdict"] == "INCONCLUSIVE" for v in strategies_only.values())
            else "NO-GO"
        )
        hres["qualifying_strategies"] = gos
        results["horizons"][hname] = hres
        print(f"  -> horizon verdict: {hres['horizon_verdict']}")

    (args.out / "experiment_a_results.json").write_text(json.dumps(results, indent=2, default=str))
    print(f"\nwrote {args.out}/experiment_a_results.json")


if __name__ == "__main__":
    main()
