"""
Experiments A0 / B / D1 / D2 — calibrated three-class directional model.

One architecture (L2 multinomial logistic regression), one set of splits, one
set of evaluation timestamps, one execution model. Only the feature set
differs, so any difference in results is attributable to the features.

Incorporates every fix from HARNESS_AUDIT.md:
  * trades may not settle past their evaluation window (entry delay included)
  * bootstrap blocks defined in elapsed time, not trade counts
  * empty folds disclosed and counted in the profitable-fold rate
  * a genuine buy-and-hold benchmark alongside the repeated-entry control
  * baselines evaluated on the strategy's own timestamps
  * three-class Brier over calibrated UP / DOWN / NEUTRAL probabilities

Usage:
    PYTHONPATH=src python scripts/run_experiments_bd.py --data DIR --out DIR
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from btcintel.history.labels import label_outcomes, walk_forward_splits
from btcintel.research.execution import (
    COST_GRID_BPS,
    EXECUTION_DELAY,
    FundingBook,
    MinutePricer,
    block_from_elapsed,
    buy_and_hold,
    simulate,
)
from btcintel.research.features import build_features
from btcintel.research.metrics import (
    block_bootstrap_ci,
    max_drawdown,
    profit_factor,
    summarize,
    verdict,
)
from btcintel.research.model import (
    FEATURE_SETS,
    assemble,
    fit_calibrate_predict,
    reliability,
    three_class_brier,
    three_class_brier_skill,
)

HORIZONS = {"4h": 4, "24h": 24, "1h": 1}   # priority order per instruction
MIN_TRADES = {"1h": 500, "4h": 300, "24h": 150}
BURNED_FOLDS_FROM = pd.Timestamp("2026-01-01", tz="UTC")


def matched_baseline(ledger: pd.DataFrame, pricer, hbars: int, bars: pd.DataFrame,
                     side: int, cost_bps: float = 25.0) -> dict:
    """
    Always-long (or always-short) restricted to the strategy's own entries.

    Isolates signal value from exposure selection: the baseline takes the
    same timestamps, so only the direction decision differs.
    """
    if ledger.empty:
        return {"trades": 0}
    r = (ledger["exit_price"] / ledger["entry_price"] - 1.0) * side - cost_bps / 10_000.0
    r = r.to_numpy(dtype=float)
    return {
        "trades": int(len(r)),
        "net_expectancy_bps": float(r.mean() * 10_000),
        "net_profit_factor": profit_factor(r),
        "win_rate": float((r > 0).mean()),
    }


def fold_table(ledger: pd.DataFrame, spans: list[tuple]) -> dict:
    """Per-fold results, with empty folds listed rather than skipped."""
    rows, empty = [], []
    for idx, start, end in spans:
        if ledger.empty:
            empty.append(idx)
            continue
        m = (ledger["entry_time"] >= start) & (ledger["entry_time"] < end)
        sub = ledger[m]
        if sub.empty:
            empty.append(idx)
            rows.append({"fold": idx, "start": start.date().isoformat(),
                         "trades": 0, "total_net": 0.0, "net_bps": None})
            continue
        rows.append({
            "fold": idx,
            "start": start.date().isoformat(),
            "end": end.date().isoformat(),
            "trades": int(len(sub)),
            "net_bps": float(sub["net_return_normal"].mean() * 10_000),
            "total_net": float(sub["net_return_normal"].sum()),
            "burned": bool(start >= BURNED_FOLDS_FROM),
        })
    populated = [r for r in rows if r["trades"] > 0]
    return {
        "folds": rows,
        "empty_folds": empty,
        "populated_folds": len(populated),
        "total_folds": len(spans),
        # Gate uses ALL folds, so sparse coverage cannot flatter the rate.
        "profitable_fold_rate_all": (
            float(np.mean([r["total_net"] > 0 for r in rows])) if rows else float("nan")
        ),
        "profitable_fold_rate_populated": (
            float(np.mean([r["total_net"] > 0 for r in populated]))
            if populated else float("nan")
        ),
    }


def cost_sensitivity(ledger: pd.DataFrame) -> dict:
    """Diagnostic only. Qualification is judged at 25 and 40 bps."""
    if ledger.empty:
        return {}
    out = {}
    for c in COST_GRID_BPS:
        col = f"net_bps_{int(c)}"
        r = ledger[col].to_numpy(dtype=float)
        out[f"{int(c)}bps"] = {
            "net_profit_factor": profit_factor(r),
            "net_expectancy_bps": float(r.mean() * 10_000),
            "max_drawdown": max_drawdown(r),
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    bars = pd.read_pickle(args.data / "spot_1h.pkl").reset_index(drop=True)
    fut = pd.read_pickle(args.data / "fut_1h.pkl").reset_index(drop=True)
    minute = pd.read_pickle(args.data / "spot_1m.pkl")
    funding = pd.read_pickle(args.data / "funding.pkl")
    oi = pd.read_pickle(args.data / "open_interest.pkl")

    # Align futures onto the spot index so CVD features are timestamp-matched.
    fut = (
        fut.set_index("open_time")
        .reindex(bars["open_time"])
        .reset_index()
        .rename(columns={"index": "open_time"})
    )
    fut["open_time"] = bars["open_time"]

    pricer = MinutePricer(minute)
    book = FundingBook(funding)
    f = build_features(bars)

    splits = walk_forward_splits(
        bars["open_time"].iloc[0].normalize(), bars["open_time"].iloc[-1].normalize()
    )
    print(f"folds={len(splits)}  bars={len(bars):,}")

    results = {
        "generated_utc": pd.Timestamp.now("UTC").isoformat(),
        "model": "L2 multinomial logistic regression, isotonic-calibrated",
        "research_venue": "Binance BTCUSDT spot (futures for CVD/OI/funding)",
        "execution_venue": "Binance BTCUSDT spot 1m opens",
        "note": "Not validated Hyperliquid profitability.",
        "entry_gate": {"min_probability": 0.60, "min_separation": 0.20},
        "folds": len(splits),
        "burned_folds_from": BURNED_FOLDS_FROM.isoformat(),
        "feature_sets": {},
    }

    t = bars["open_time"]
    for fs in FEATURE_SETS:
        X = assemble(fs, f, bars, fut, oi, funding)
        print(f"\n########## feature set {fs}  ({X.shape[1]} features) ##########")
        results["feature_sets"][fs] = {"n_features": int(X.shape[1]), "horizons": {}}

        for hname, hbars in HORIZONS.items():
            labelled = label_outcomes(bars, horizon_bars=hbars)
            y = labelled["outcome"]
            horizon_td = pd.Timedelta(hours=hbars)
            settle = pd.Timedelta(hours=1) + EXECUTION_DELAY + horizon_td

            preds, spans, ledgers = [], [], []
            for s in splits:
                tr = ((t >= s.train_start) & (t < s.train_end)).to_numpy()
                ca = ((t >= s.calib_start) & (t < s.calib_end)).to_numpy()
                # Purge on the REALIZED settlement time, not the signal time.
                te = ((t >= s.test_start + pd.Timedelta(hours=24))
                      & (t + settle <= s.test_end)).to_numpy()
                if te.sum() == 0:
                    spans.append((s.index, s.test_start, s.test_end))
                    continue

                fp = fit_calibrate_predict(X, y, t, tr, ca, te)
                spans.append((s.index, s.test_start, s.test_end))
                if fp is None:
                    continue
                preds.append(fp)

                sig = pd.Series(0.0, index=bars.index)
                sig.iloc[fp.index] = fp.signal.to_numpy()
                led = simulate(sig, bars, pricer, hbars, funding=book,
                               window_end=s.test_end)
                if not led.empty:
                    ledgers.append(led)

            if not preds:
                results["feature_sets"][fs]["horizons"][hname] = {
                    "verdict": "INCONCLUSIVE", "reason": "no fold produced a model"
                }
                print(f"  {hname:4} INCONCLUSIVE (no fold produced a model)")
                continue

            proba = pd.concat([p.proba for p in preds], ignore_index=True)
            truth = pd.concat([p.truth for p in preds], ignore_index=True)
            bs = three_class_brier(proba, truth)
            bss = three_class_brier_skill(proba, truth)

            ledger = (pd.concat(ledgers, ignore_index=True)
                      if ledgers else pd.DataFrame())
            if ledger.empty:
                results["feature_sets"][fs]["horizons"][hname] = {
                    "verdict": "INCONCLUSIVE",
                    "reason": "entry gate admitted no trades",
                    "gated_signals": 0,
                    "three_class_brier": bs,
                    "three_class_brier_skill": bss,
                    "evaluated_observations": int(len(truth)),
                }
                print(f"  {hname:4} INCONCLUSIVE  gate admitted 0 trades  "
                      f"BSS={bss:+.4f} (n={len(truth):,} obs)")
                continue

            block = block_from_elapsed(ledger, days=7.0)
            s_norm = summarize(ledger, "net_return_normal", block=block)
            s_str = summarize(ledger, "net_return_stressed", block=block)
            ft = fold_table(ledger, spans)
            v, reasons = verdict(s_norm, s_str, MIN_TRADES[hname],
                                 ft["profitable_fold_rate_all"])
            if bss < 0.05:
                v = "NO-GO" if v == "GO" else v
                reasons.append(f"Brier skill {bss:+.4f} < 0.05")

            bh = []
            for _, st, en in spans:
                h = buy_and_hold(pricer, st, en)
                if h:
                    bh.append(h["net_return"])

            results["feature_sets"][fs]["horizons"][hname] = {
                "verdict": v,
                "failed": reasons,
                "three_class_brier": bs,
                "three_class_brier_skill": bss,
                "evaluated_observations": int(len(truth)),
                "normal_costs": s_norm,
                "stressed_costs": s_str,
                "cost_sensitivity": cost_sensitivity(ledger),
                "bootstrap_block_trades": block,
                "folds": ft,
                "matched_always_long": matched_baseline(ledger, pricer, hbars, bars, 1),
                "matched_always_short": matched_baseline(ledger, pricer, hbars, bars, -1),
                "buy_and_hold_per_fold_mean_net": (
                    float(np.mean(bh)) if bh else float("nan")
                ),
                "skipped_boundary": int(sum(l.attrs.get("skipped_boundary", 0)
                                            for l in ledgers)),
                "reliability": reliability(proba, truth),
            }
            print(
                f"  {hname:4} {v:13} n={s_norm['trades']:5} "
                f"PF={s_norm['net_profit_factor']:.3f} "
                f"exp={s_norm['net_expectancy_bps']:+7.2f}bps "
                f"BSS={bss:+.4f} folds+={ft['profitable_fold_rate_all']:.0%}"
            )

    (args.out / "experiments_bd_results.json").write_text(
        json.dumps(results, indent=2, default=str)
    )
    print(f"\nwrote {args.out}/experiments_bd_results.json")


if __name__ == "__main__":
    main()
