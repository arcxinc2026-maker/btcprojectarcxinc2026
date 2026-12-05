"""
Performance and calibration metrics, with block-bootstrap confidence bounds.

Directional accuracy and trade profitability are reported separately and
never conflated: a strategy can be right more often than not and still lose
money after costs, and the reverse.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

#: Block bootstrap settings, per spec.
BOOTSTRAP_RESAMPLES = 1000
BOOTSTRAP_CONFIDENCE = 0.95


def profit_factor(returns: np.ndarray) -> float:
    """Sum of wins over absolute sum of losses. inf when there are no losses."""
    wins = returns[returns > 0].sum()
    losses = -returns[returns < 0].sum()
    if losses == 0:
        return float("inf") if wins > 0 else float("nan")
    return float(wins / losses)


def max_drawdown(returns: np.ndarray) -> float:
    """Maximum peak-to-trough drawdown of the cumulative additive curve."""
    if len(returns) == 0:
        return float("nan")
    equity = np.cumsum(returns)
    peak = np.maximum.accumulate(equity)
    return float(np.min(equity - peak))


def block_bootstrap_ci(
    returns: np.ndarray,
    block: int,
    resamples: int = BOOTSTRAP_RESAMPLES,
    confidence: float = BOOTSTRAP_CONFIDENCE,
    seed: int = 12345,
) -> tuple[float, float]:
    """
    Confidence interval on mean trade return, preserving serial dependence.

    Overlapping outcome windows make individual trades non-independent, so an
    iid bootstrap would understate the interval. Blocks are at least the
    horizon length.
    """
    n = len(returns)
    if n == 0:
        return (float("nan"), float("nan"))
    # With fewer than three blocks the resamples are near-copies of the whole
    # series and the interval is meaningless (it can even exclude the mean).
    if n < 3 * block:
        return (float("nan"), float("nan"))
    block = max(1, min(block, n))
    n_blocks = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    starts_max = max(1, n - block + 1)

    means = np.empty(resamples)
    for r in range(resamples):
        starts = rng.integers(0, starts_max, size=n_blocks)
        sample = np.concatenate([returns[s:s + block] for s in starts])[:n]
        means[r] = sample.mean()

    lo = float(np.quantile(means, (1 - confidence) / 2))
    hi = float(np.quantile(means, 1 - (1 - confidence) / 2))
    return (lo, hi)


def brier_score(prob_up: np.ndarray, outcome_up: np.ndarray) -> float:
    """Mean squared error of a probabilistic forecast of the UP event."""
    if len(prob_up) == 0:
        return float("nan")
    return float(np.mean((prob_up - outcome_up) ** 2))


def brier_skill_score(prob_up: np.ndarray, outcome_up: np.ndarray) -> float:
    """
    Skill against the unconditional base rate.

    Positive means the forecast beats always predicting the sample base rate.
    """
    if len(outcome_up) == 0:
        return float("nan")
    base = float(np.mean(outcome_up))
    ref = float(np.mean((base - outcome_up) ** 2))
    if ref == 0:
        return float("nan")
    return float(1.0 - brier_score(prob_up, outcome_up) / ref)


def calibration_table(
    prob_up: np.ndarray, outcome_up: np.ndarray, bins: int = 10
) -> pd.DataFrame:
    """Observed frequency against predicted probability, by bin."""
    if len(prob_up) == 0:
        return pd.DataFrame(columns=["bin_mid", "n", "predicted", "observed"])
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(prob_up, edges) - 1, 0, bins - 1)
    rows = []
    for b in range(bins):
        m = idx == b
        if not m.any():
            continue
        rows.append(
            {
                "bin_mid": (edges[b] + edges[b + 1]) / 2,
                "n": int(m.sum()),
                "predicted": float(prob_up[m].mean()),
                "observed": float(outcome_up[m].mean()),
            }
        )
    return pd.DataFrame(rows)


def summarize(
    ledger: pd.DataFrame,
    return_col: str = "net_return_normal",
    block: int = 24,
) -> dict:
    """Headline performance for one strategy, one horizon, one cost scenario."""
    if ledger.empty:
        return {"trades": 0, "note": "no trades"}

    r = ledger[return_col].to_numpy(dtype=float)
    gross = ledger["gross_return"].to_numpy(dtype=float)
    lo, hi = block_bootstrap_ci(r, block=block)

    longs = ledger[ledger["side"] > 0][return_col].to_numpy(dtype=float)
    shorts = ledger[ledger["side"] < 0][return_col].to_numpy(dtype=float)

    return {
        "trades": int(len(r)),
        "win_rate": float((r > 0).mean()),
        "directional_accuracy": float((gross > 0).mean()),
        "gross_profit_factor": profit_factor(gross),
        "net_profit_factor": profit_factor(r),
        "net_expectancy": float(r.mean()),
        "net_expectancy_bps": float(r.mean() * 10_000),
        "total_net_return": float(r.sum()),
        "max_drawdown": max_drawdown(r),
        "ci95_low": lo,
        "ci95_high": hi,
        "ci95_low_bps": lo * 10_000,
        "ci95_reliable": bool(len(r) >= 3 * block),
        "long_trades": int(len(longs)),
        "long_expectancy_bps": float(longs.mean() * 10_000) if len(longs) else float("nan"),
        "long_profit_factor": profit_factor(longs) if len(longs) else float("nan"),
        "short_trades": int(len(shorts)),
        "short_expectancy_bps": float(shorts.mean() * 10_000) if len(shorts) else float("nan"),
        "short_profit_factor": profit_factor(shorts) if len(shorts) else float("nan"),
        "mean_hold_hours": float(ledger["hold_hours"].mean()),
    }


def verdict(
    summary_normal: dict,
    summary_stressed: dict,
    min_trades: int,
    fold_win_rate: float | None = None,
) -> tuple[str, list[str]]:
    """
    GO / NO-GO / INCONCLUSIVE against the frozen thresholds.

    INCONCLUSIVE is reserved for insufficient evidence. Failing a threshold on
    adequate evidence is NO-GO, not INCONCLUSIVE.
    """
    reasons: list[str] = []
    n = summary_normal.get("trades", 0)

    if n < min_trades:
        return "INCONCLUSIVE", [f"{n} trades < {min_trades} required"]

    pf_n = summary_normal.get("net_profit_factor", float("nan"))
    pf_s = summary_stressed.get("net_profit_factor", float("nan"))
    exp_n = summary_normal.get("net_expectancy", float("nan"))
    lo = summary_normal.get("ci95_low", float("nan"))

    if not (pf_n >= 1.30):
        reasons.append(f"net PF {pf_n:.3f} < 1.30 at 25bps")
    if not (pf_s >= 1.10):
        reasons.append(f"net PF {pf_s:.3f} < 1.10 at 40bps")
    if not (exp_n > 0):
        reasons.append(f"net expectancy {exp_n * 10_000:.2f}bps <= 0")
    if np.isnan(lo):
        reasons.append("95% CI not estimable (sample too short for block bootstrap)")
    elif not (lo > 0):
        reasons.append(f"95% CI lower bound {lo * 10_000:.2f}bps <= 0")
    if fold_win_rate is not None and fold_win_rate < 0.75:
        reasons.append(f"profitable folds {fold_win_rate:.0%} < 75%")

    return ("GO", []) if not reasons else ("NO-GO", reasons)
