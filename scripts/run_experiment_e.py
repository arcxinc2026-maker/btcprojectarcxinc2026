"""
Experiment E — US session directional forecasting.

Implements EXPERIMENT_E_SPEC.md exactly: six model comparisons, forecasts at
08:00 and 12:00 America/New_York, and two bias policies evaluated with
explicit per-side cost accounting.

Usage:
    PYTHONPATH=src python scripts/run_experiment_e.py --data DIR --out DIR
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

from btcintel.research.execution import COST_GRID_BPS, MinutePricer
from btcintel.research.metrics import block_bootstrap_ci, max_drawdown, profit_factor
from btcintel.research.model import (
    CLASSES,
    MIN_PROBABILITY,
    MIN_SEPARATION,
    make_model,
    reliability,
    three_class_brier,
)
from btcintel.research.sessions import MODELS, NOON_EXTRA, TZ, build_sessions

MIN_TRADES = 300
MIN_BRIER_SKILL = 0.05
COST_PER_SIDE_NORMAL = 12.5 / 10_000.0
COST_PER_SIDE_STRESSED = 20.0 / 10_000.0

TRAIN_MONTHS, CALIB_MONTHS, TEST_MONTHS = 18, 6, 3


def session_folds(dates: pd.DatetimeIndex) -> list[dict]:
    """Chronological 18/6/3-month folds over session dates."""
    mo = pd.DateOffset(months=1)
    start, end = dates.min(), dates.max()
    folds, i, tr_start = [], 0, start
    while True:
        tr_end = tr_start + mo * TRAIN_MONTHS
        ca_end = tr_end + mo * CALIB_MONTHS
        te_end = ca_end + mo * TEST_MONTHS
        if te_end > end:
            break
        folds.append({
            "index": i, "train": (tr_start, tr_end),
            "calib": (tr_end, ca_end), "test": (ca_end, te_end),
        })
        tr_start = tr_start + mo * TEST_MONTHS
        i += 1
    return folds


def baseline_proba(y_train: pd.Series, n: int) -> pd.DataFrame:
    """Training-derived unconditional class frequencies, repeated n times."""
    freq = y_train.value_counts(normalize=True)
    row = [float(freq.get(c, 0.0)) for c in CLASSES]
    return pd.DataFrame([row] * n, columns=CLASSES)


def gate(proba: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Apply the 60% / 20pp entry gate. Returns (signal, predicted class)."""
    p = proba[CLASSES].to_numpy()
    order = np.argsort(p, axis=1)
    p_max = p[np.arange(len(p)), order[:, -1]]
    p_2nd = p[np.arange(len(p)), order[:, -2]]
    pred = np.array(CLASSES)[order[:, -1]]
    ok = (p_max >= MIN_PROBABILITY) & ((p_max - p_2nd) >= MIN_SEPARATION)
    sig = np.where(ok & (pred == "UP"), 1.0, np.where(ok & (pred == "DOWN"), -1.0, 0.0))
    return sig, pred


def fit_predict(X, y, tr, ca, te) -> pd.DataFrame | None:
    """Fit on train, calibrate on calibration, return calibrated test probs."""
    ok = X.replace([np.inf, -np.inf], np.nan).notna().all(axis=1) & y.notna()
    tr, ca, te = tr & ok, ca & ok, te & ok
    if tr.sum() < 200 or ca.sum() < 60 or te.sum() < 5:
        return None
    if y[tr].nunique() < 3 or y[ca].nunique() < 3:
        return None
    Xc = X.replace([np.inf, -np.inf], np.nan)
    m = make_model()
    m.fit(Xc[tr], y[tr])
    cal = CalibratedClassifierCV(FrozenEstimator(m), method="isotonic")
    cal.fit(Xc[ca], y[ca])
    proba = pd.DataFrame(cal.predict_proba(Xc[te]), columns=list(cal.classes_))
    for c in CLASSES:
        if c not in proba:
            proba[c] = 0.0
    proba.index = Xc.index[te]
    return proba[CLASSES]


def price_at(pricer: MinutePricer, when: pd.Timestamp, delay_s: int = 0):
    f = pricer.fill_at_or_after(when + pd.Timedelta(seconds=delay_s))
    return None if f is None else f.price


def run_policies(rows: pd.DataFrame, pricer: MinutePricer) -> pd.DataFrame:
    """
    Simulate Policy A and Policy B on the same sessions.

    Cost is charged per side, so a noon reversal pays four sides and a plain
    hold pays two.
    """
    out = []
    for date, r in rows.iterrows():
        if r["am_signal"] == 0:
            continue
        t_open = date.tz_convert(TZ).replace(hour=8)
        t_noon = date.tz_convert(TZ).replace(hour=12)
        t_close = date.tz_convert(TZ).replace(hour=16)

        p_in = price_at(pricer, t_open, 60)
        p_mid = price_at(pricer, t_noon, 60)
        p_out = price_at(pricer, t_close)
        if p_in is None or p_mid is None or p_out is None:
            continue

        side = int(r["am_signal"])
        gross_a = side * (p_out / p_in - 1.0)

        # Policy B decision at noon.
        p_up, p_dn = r["pm_p_up"], r["pm_p_down"]
        p_orig = p_up if side > 0 else p_dn
        p_opp = p_dn if side > 0 else p_up
        if (p_opp >= MIN_PROBABILITY) and ((p_opp - p_orig) >= MIN_SEPARATION):
            action, sides_b = "reverse", 4
            gross_b = side * (p_mid / p_in - 1.0) + (-side) * (p_out / p_mid - 1.0)
        elif p_orig >= MIN_PROBABILITY:
            action, sides_b = "hold", 2
            gross_b = gross_a
        else:
            action, sides_b = "flat", 2
            gross_b = side * (p_mid / p_in - 1.0)

        row = {
            "date": date, "side": side, "action_b": action,
            "gross_a": gross_a, "gross_b": gross_b,
            "net_a": gross_a - 2 * COST_PER_SIDE_NORMAL,
            "net_b": gross_b - sides_b * COST_PER_SIDE_NORMAL,
            "net_a_stressed": gross_a - 2 * COST_PER_SIDE_STRESSED,
            "net_b_stressed": gross_b - sides_b * COST_PER_SIDE_STRESSED,
            "entry_time": t_open.tz_convert("UTC"),
            "weekday": int(r["weekday"]),
        }
        for c in COST_GRID_BPS:
            row[f"net_a_bps_{int(c)}"] = gross_a - 2 * (c / 2) / 10_000.0
        out.append(row)
    return pd.DataFrame(out)


def perf(returns: np.ndarray, block: int = 7) -> dict:
    if len(returns) == 0:
        return {"trades": 0}
    lo, hi = block_bootstrap_ci(returns, block=block)
    return {
        "trades": int(len(returns)),
        "win_rate": float((returns > 0).mean()),
        "net_profit_factor": profit_factor(returns),
        "net_expectancy_bps": float(returns.mean() * 10_000),
        "max_drawdown": max_drawdown(returns),
        "ci95_low_bps": lo * 10_000 if not np.isnan(lo) else float("nan"),
        "ci95_high_bps": hi * 10_000 if not np.isnan(hi) else float("nan"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    spot = pd.read_pickle(args.data / "spot_1h.pkl")
    fut = pd.read_pickle(args.data / "fut_1h.pkl")
    oi = pd.read_pickle(args.data / "open_interest.pkl")
    funding = pd.read_pickle(args.data / "funding.pkl")
    pricer = MinutePricer(pd.read_pickle(args.data / "spot_1m.pkl"))

    sess = build_sessions(spot, fut, oi, funding)
    total = len(sess)
    sess = sess[sess["complete"]].copy()
    print(f"sessions: {total} built, {len(sess)} complete, "
          f"{int(sess['is_weekday'].sum())} weekday")

    folds = session_folds(sess.index)
    print(f"folds: {len(folds)}")

    results = {
        "generated_utc": pd.Timestamp.now("UTC").isoformat(),
        "experiment": "E — US session directional forecasting",
        "spec_commit": "a04ac16 (frozen before run)",
        "research_venue": "Binance BTCUSDT",
        "note": "Not validated Hyperliquid profitability.",
        "sessions_built": int(total),
        "sessions_complete": int(len(sess)),
        "folds": len(folds),
        "configurations": len(MODELS),
        "macro_data": "not included — no free correctly-timestamped source verified",
        "populations": {},
    }

    for pop_name, pop in (("weekday", sess[sess["is_weekday"]]),
                          ("weekend", sess[~sess["is_weekday"]])):
        print(f"\n########## population: {pop_name}  (n={len(pop)}) ##########")
        dist = pop["outcome_am"].value_counts(normalize=True).to_dict()
        pop_res = {
            "sessions": int(len(pop)),
            "class_distribution_am": {k: round(float(v), 4) for k, v in dist.items()},
            "models": {},
        }

        for mname, feats in MODELS.items():
            am_parts, pm_parts, base_parts, truth_parts = [], [], [], []
            fold_rows = []

            for fd in folds:
                in_tr = (pop.index >= fd["train"][0]) & (pop.index < fd["train"][1])
                in_ca = (pop.index >= fd["calib"][0]) & (pop.index < fd["calib"][1])
                in_te = (pop.index >= fd["test"][0]) & (pop.index < fd["test"][1])
                if in_te.sum() == 0 or in_tr.sum() == 0:
                    fold_rows.append({"fold": fd["index"], "trades": 0, "total_net": 0.0})
                    continue

                y_am = pop["outcome_am"]
                if mname == "M0_unconditional":
                    idx = pop.index[in_te]
                    pa = baseline_proba(y_am[in_tr].dropna(), len(idx)); pa.index = idx
                    pp = pa.copy()
                else:
                    Xam = pop[feats]
                    pa = fit_predict(Xam, y_am, in_tr, in_ca, in_te)
                    Xpm = pop[feats + NOON_EXTRA]
                    pp = fit_predict(Xpm, pop["outcome_pm"], in_tr, in_ca, in_te)
                    if pa is None or pp is None:
                        fold_rows.append({"fold": fd["index"], "trades": 0,
                                          "total_net": 0.0})
                        continue

                common = pa.index.intersection(pp.index)
                pa, pp = pa.loc[common], pp.loc[common]
                am_parts.append(pa)
                pm_parts.append(pp)
                base = baseline_proba(y_am[in_tr].dropna(), len(common))
                base.index = common
                base_parts.append(base)
                truth_parts.append(y_am.loc[common])

                sig, _ = gate(pa)
                rows = pd.DataFrame({
                    "am_signal": sig,
                    "pm_p_up": pp["UP"].to_numpy(),
                    "pm_p_down": pp["DOWN"].to_numpy(),
                    "weekday": pop.loc[common, "weekday"].to_numpy(),
                }, index=common)
                led = run_policies(rows, pricer)
                fold_rows.append({
                    "fold": fd["index"],
                    "trades": int(len(led)),
                    "total_net": float(led["net_a"].sum()) if len(led) else 0.0,
                    "start": str(fd["test"][0].date()),
                })
                if len(led):
                    led["fold"] = fd["index"]
                    fold_rows[-1]["_ledger"] = led

            ledgers = [r.pop("_ledger") for r in fold_rows if "_ledger" in r]
            if not am_parts:
                pop_res["models"][mname] = {"verdict": "INCONCLUSIVE",
                                            "reason": "no fold produced a model"}
                print(f"  {mname:22} INCONCLUSIVE (no model)")
                continue

            proba = pd.concat(am_parts)
            truth = pd.concat(truth_parts)
            basep = pd.concat(base_parts)
            bs = three_class_brier(proba, truth)
            bs_base = three_class_brier(basep, truth)
            skill = float(1.0 - bs / bs_base) if bs_base else float("nan")

            entry = {
                "evaluated_sessions": int(len(truth)),
                "three_class_brier": bs,
                "baseline_brier_training_derived": bs_base,
                "brier_skill_vs_training_baseline": skill,
                "reliability": reliability(proba, truth),
                "folds": [{k: v for k, v in r.items()} for r in fold_rows],
            }

            if not ledgers:
                entry.update({"verdict": "INCONCLUSIVE",
                              "reason": "entry gate admitted no trades",
                              "trades": 0})
                pop_res["models"][mname] = entry
                print(f"  {mname:22} INCONCLUSIVE  0 trades  "
                      f"skill={skill:+.4f}  (n={len(truth)} sessions)")
                continue

            led = pd.concat(ledgers, ignore_index=True)
            a = led["net_a"].to_numpy(dtype=float)
            b = led["net_b"].to_numpy(dtype=float)
            diff = b - a
            d_lo, d_hi = block_bootstrap_ci(diff, block=7)

            prof_folds = [r["total_net"] > 0 for r in fold_rows]
            fold_rate = float(np.mean(prof_folds)) if prof_folds else float("nan")

            reasons = []
            if len(a) < MIN_TRADES:
                reasons.append(f"{len(a)} trades < {MIN_TRADES}")
            pf_n = profit_factor(a)
            pf_s = profit_factor(led["net_a_stressed"].to_numpy(dtype=float))
            if not (pf_n >= 1.30):
                reasons.append(f"net PF {pf_n:.3f} < 1.30")
            if not (pf_s >= 1.10):
                reasons.append(f"stressed PF {pf_s:.3f} < 1.10")
            lo, _ = block_bootstrap_ci(a, block=7)
            if np.isnan(lo) or lo <= 0:
                reasons.append("95% CI lower bound not positive")
            if fold_rate < 0.75:
                reasons.append(f"profitable folds {fold_rate:.0%} < 75%")
            if not (skill >= MIN_BRIER_SKILL):
                reasons.append(f"Brier skill {skill:+.4f} < {MIN_BRIER_SKILL}")

            verdict = "GO" if not reasons else (
                "INCONCLUSIVE" if len(a) < MIN_TRADES and len(reasons) == 1 else "NO-GO"
            )

            entry.update({
                "verdict": verdict,
                "failed": reasons,
                "policy_a": perf(a),
                "policy_b": perf(b),
                "policy_a_stressed": perf(led["net_a_stressed"].to_numpy(dtype=float)),
                "revision_actions": led["action_b"].value_counts().to_dict(),
                "paired_b_minus_a_bps": float(diff.mean() * 10_000),
                "paired_ci95_low_bps": d_lo * 10_000 if not np.isnan(d_lo) else None,
                "paired_ci95_high_bps": d_hi * 10_000 if not np.isnan(d_hi) else None,
                "revision_improves": bool((not np.isnan(d_lo)) and d_lo > 0),
                "long_trades": int((led["side"] > 0).sum()),
                "short_trades": int((led["side"] < 0).sum()),
                "long_expectancy_bps": float(
                    led.loc[led["side"] > 0, "net_a"].mean() * 10_000)
                if (led["side"] > 0).any() else None,
                "short_expectancy_bps": float(
                    led.loc[led["side"] < 0, "net_a"].mean() * 10_000)
                if (led["side"] < 0).any() else None,
                "profitable_fold_rate": fold_rate,
                "cost_sensitivity": {
                    f"{int(c)}bps": {
                        "net_profit_factor": profit_factor(
                            led[f"net_a_bps_{int(c)}"].to_numpy(dtype=float)),
                        "net_expectancy_bps": float(
                            led[f"net_a_bps_{int(c)}"].mean() * 10_000),
                    } for c in COST_GRID_BPS
                },
            })
            pop_res["models"][mname] = entry
            print(
                f"  {mname:22} {verdict:13} n={len(a):4} "
                f"PF={pf_n:.3f} expA={a.mean()*10_000:+7.2f}bps "
                f"expB={b.mean()*10_000:+7.2f}bps skill={skill:+.4f} "
                f"folds+={fold_rate:.0%}"
            )

        results["populations"][pop_name] = pop_res

    (args.out / "experiment_e_results.json").write_text(
        json.dumps(results, indent=2, default=str)
    )
    print(f"\nwrote {args.out}/experiment_e_results.json")


if __name__ == "__main__":
    main()
