"""
Calibrated three-class directional model.

L2-regularized multinomial logistic regression over {UP, DOWN, NEUTRAL},
fitted on the training window, calibrated on the calibration window, and
evaluated on the test window. Architecture and hyperparameters are fixed in
advance: no search, no per-fold tuning.

Four matched feature sets share one architecture, one set of splits, one set
of evaluation timestamps and one execution model, so differences between
them are attributable to the features alone.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CLASSES = ["DOWN", "NEUTRAL", "UP"]

#: Fixed in advance. No hyperparameter search is performed.
L2_C = 1.0
MAX_ITER = 2000
RANDOM_STATE = 20261204

#: Entry gates, per spec amendment 1.1.
MIN_PROBABILITY = 0.60
MIN_SEPARATION = 0.20


# --------------------------------------------------------------- features --

def _norm_cvd(df: pd.DataFrame, col: str, window: int) -> pd.Series:
    """
    Net taker volume over a window, normalized by volume traded in it.

    Bounded in [-1, 1] and comparable across regimes, which a raw BTC sum is
    not. Shifted one bar so only closed candles contribute.
    """
    net = df[col].rolling(window, min_periods=window).sum()
    vol = df["volume"].rolling(window, min_periods=window).sum()
    return (net / vol.replace(0, np.nan)).shift(1)


def asof_join(
    bars: pd.DataFrame, other: pd.DataFrame, time_col: str, value_cols: list[str]
) -> pd.DataFrame:
    """
    Backward as-of join onto bar CLOSE times.

    Only observations stamped at or before the bar's close are visible. The
    result is then lagged a further bar by the caller, so a decision taken at
    bar i never sees a value published after bar i closed.
    """
    # Datetime resolutions can differ between sources (ms vs us); merge_asof
    # refuses mismatched keys, so normalize both sides first.
    left = pd.DataFrame(
        {"close_time": (bars["open_time"] + pd.Timedelta(hours=1)).astype(
            "datetime64[ns, UTC]")}
    ).sort_values("close_time")
    right = other[[time_col] + value_cols].copy()
    right[time_col] = right[time_col].astype("datetime64[ns, UTC]")
    right = right.sort_values(time_col)
    merged = pd.merge_asof(
        left, right, left_on="close_time", right_on=time_col, direction="backward"
    )
    merged.index = bars.index
    return merged


def base_features(f: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    """A0 — OHLCV and derived structure."""
    x = pd.DataFrame(index=f.index)
    x["roc_6"] = f["roc_6"]
    x["roc_24"] = f["roc_24"]
    x["atr_pct"] = f["atr_pct"]
    x["atr_ratio"] = f["atr_ratio"]
    x["vwap_dev_24"] = f["vwap_dev_24"]
    x["vwap_dev_96"] = f["vwap_dev_96"]
    x["above_sma_24"] = f["above_sma_24"]
    x["above_sma_96"] = f["above_sma_96"]
    x["displacement"] = f["displacement"]
    x["swept_high"] = f["swept_high"]
    x["swept_low"] = f["swept_low"]
    x["bos_up"] = f["bos_up"]
    x["bos_down"] = f["bos_down"]
    c = bars["close"].shift(1)
    x["dist_hh_24"] = (c - f["hh_24"]) / c
    x["dist_ll_24"] = (c - f["ll_24"]) / c
    # Hour of day as a circle, so 23:00 and 00:00 are adjacent.
    h = f["hour_utc"]
    x["hour_sin"] = np.sin(2 * np.pi * h / 24)
    x["hour_cos"] = np.cos(2 * np.pi * h / 24)
    return x


def cvd_features(spot: pd.DataFrame, fut: pd.DataFrame) -> pd.DataFrame:
    """
    D — historical spot and futures CVD, kept separate as instructed.

    15m windows are not available: the source frame is hourly, so the
    shortest honest window is 1h. This is a stated limitation, not a
    substitution.
    """
    x = pd.DataFrame(index=spot.index)
    for w in (1, 4, 24):
        s = _norm_cvd(spot, "cvd_delta", w)
        fu = _norm_cvd(fut, "cvd_delta", w)
        x[f"spot_cvd_{w}h"] = s
        x[f"fut_cvd_{w}h"] = fu
        # Divergence: spot and perp order flow disagreeing.
        x[f"cvd_divergence_{w}h"] = s - fu
    x["spot_taker_ratio_1h"] = spot["taker_buy_ratio"].shift(1)
    x["fut_taker_ratio_1h"] = fut["taker_buy_ratio"].shift(1)
    return x


def oi_funding_features(
    bars: pd.DataFrame, oi: pd.DataFrame, funding: pd.DataFrame
) -> pd.DataFrame:
    """B — open interest and funding, joined as-of and lagged."""
    x = pd.DataFrame(index=bars.index)

    joined = asof_join(bars, oi, "oi_time", ["sum_open_interest", "sum_open_interest_value"])
    oi_btc = joined["sum_open_interest"].shift(1)
    x["oi_btc"] = oi_btc
    for w in (1, 4, 24):
        x[f"oi_change_{w}h"] = oi_btc.pct_change(w)
    # Open interest relative to its own recent history.
    x["oi_zscore_168h"] = (
        (oi_btc - oi_btc.rolling(168, min_periods=168).mean())
        / oi_btc.rolling(168, min_periods=168).std()
    )
    # Open interest rising while price falls, and the reverse.
    ret1 = bars["close"].pct_change().shift(1)
    x["oi_price_divergence"] = np.sign(x["oi_change_1h"].fillna(0)) * np.sign(ret1.fillna(0))

    fj = asof_join(bars, funding, "funding_time", ["funding_rate"])
    fr = fj["funding_rate"].shift(1)
    x["funding_rate"] = fr
    x["funding_zscore_30d"] = (
        (fr - fr.rolling(90, min_periods=90).mean()) / fr.rolling(90, min_periods=90).std()
    )
    return x


FEATURE_SETS = ("A0", "B", "D1", "D2")


def assemble(
    name: str,
    f: pd.DataFrame,
    bars: pd.DataFrame,
    fut: pd.DataFrame,
    oi: pd.DataFrame,
    funding: pd.DataFrame,
) -> pd.DataFrame:
    a0 = base_features(f, bars)
    if name == "A0":
        return a0
    if name == "B":
        return pd.concat([a0, oi_funding_features(bars, oi, funding)], axis=1)
    if name == "D1":
        return pd.concat([a0, cvd_features(bars, fut)], axis=1)
    if name == "D2":
        return pd.concat(
            [a0, oi_funding_features(bars, oi, funding), cvd_features(bars, fut)],
            axis=1,
        )
    raise ValueError(f"unknown feature set {name}")


# ------------------------------------------------------------------ model --

def make_model() -> Pipeline:
    """Fixed architecture. Scaler is fitted on training data only."""
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "clf",
                LogisticRegression(
                    penalty="l2",
                    C=L2_C,
                    solver="lbfgs",
                    max_iter=MAX_ITER,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


@dataclass
class FoldPrediction:
    #: Positional row indices actually scored, after dropping rows with
    #: missing or infinite features. Callers must use these rather than the
    #: raw test mask, which is wider.
    index: np.ndarray
    times: pd.Series
    proba: pd.DataFrame          # columns DOWN / NEUTRAL / UP
    truth: pd.Series             # realized class label
    signal: pd.Series            # +1 / -1 / 0 after the entry gate


def fit_calibrate_predict(
    X: pd.DataFrame,
    y: pd.Series,
    times: pd.Series,
    train_mask: np.ndarray,
    calib_mask: np.ndarray,
    test_mask: np.ndarray,
) -> FoldPrediction | None:
    """
    Fit on train, calibrate on calibration, predict on test.

    No test-window information touches scaling, fitting or thresholds.
    Returns None when any window lacks usable rows or classes.
    """
    # Divisions by near-zero (volume, rolling std) can yield infinities,
    # which notna() does not catch. Treat them as missing rather than
    # letting them reach the scaler.
    X = X.replace([np.inf, -np.inf], np.nan)
    ok = X.notna().all(axis=1) & y.notna()
    tr = train_mask & ok.to_numpy()
    ca = calib_mask & ok.to_numpy()
    te = test_mask & ok.to_numpy()

    if tr.sum() < 500 or ca.sum() < 200 or te.sum() < 10:
        return None
    if len(np.unique(y[tr])) < 3 or len(np.unique(y[ca])) < 3:
        return None

    model = make_model()
    model.fit(X[tr], y[tr])

    # FrozenEstimator replaces the removed cv="prefit": the model is fitted
    # on the training window and is NOT refitted during calibration, so the
    # calibration window informs probabilities only, never the fit.
    calibrated = CalibratedClassifierCV(FrozenEstimator(model), method="isotonic")
    calibrated.fit(X[ca], y[ca])

    proba = pd.DataFrame(
        calibrated.predict_proba(X[te]), columns=list(calibrated.classes_)
    )
    for c in CLASSES:
        if c not in proba.columns:
            proba[c] = 0.0
    proba = proba[CLASSES]

    top = proba.to_numpy()
    order = np.argsort(top, axis=1)
    p_max = top[np.arange(len(top)), order[:, -1]]
    p_second = top[np.arange(len(top)), order[:, -2]]
    pred = np.array(CLASSES)[order[:, -1]]

    gate = (p_max >= MIN_PROBABILITY) & ((p_max - p_second) >= MIN_SEPARATION)
    signal = np.where(gate & (pred == "UP"), 1.0,
                      np.where(gate & (pred == "DOWN"), -1.0, 0.0))

    return FoldPrediction(
        index=np.flatnonzero(te),
        times=times[te].reset_index(drop=True),
        proba=proba.reset_index(drop=True),
        truth=y[te].reset_index(drop=True),
        signal=pd.Series(signal),
    )


# ------------------------------------------------------------ calibration --

def three_class_brier(proba: pd.DataFrame, truth: pd.Series) -> float:
    """Mean squared error over the full {DOWN, NEUTRAL, UP} simplex."""
    if len(truth) == 0:
        return float("nan")
    y = pd.get_dummies(truth).reindex(columns=CLASSES, fill_value=0).to_numpy(dtype=float)
    p = proba[CLASSES].to_numpy(dtype=float)
    return float(np.mean(np.sum((p - y) ** 2, axis=1)))


def three_class_brier_skill(proba: pd.DataFrame, truth: pd.Series) -> float:
    """Skill against forecasting the unconditional three-class base rate."""
    if len(truth) == 0:
        return float("nan")
    y = pd.get_dummies(truth).reindex(columns=CLASSES, fill_value=0).to_numpy(dtype=float)
    base = y.mean(axis=0, keepdims=True).repeat(len(y), axis=0)
    ref = float(np.mean(np.sum((base - y) ** 2, axis=1)))
    if ref == 0:
        return float("nan")
    return float(1.0 - three_class_brier(proba, truth) / ref)


def reliability(proba: pd.DataFrame, truth: pd.Series, bins: int = 10) -> list[dict]:
    """Per-class reliability: predicted probability against observed rate."""
    out = []
    edges = np.linspace(0, 1, bins + 1)
    for c in CLASSES:
        p = proba[c].to_numpy()
        y = (truth == c).to_numpy().astype(float)
        idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
        for b in range(bins):
            m = idx == b
            if m.sum() < 20:
                continue
            out.append(
                {
                    "class": c,
                    "bin_mid": float((edges[b] + edges[b + 1]) / 2),
                    "n": int(m.sum()),
                    "predicted": float(p[m].mean()),
                    "observed": float(y[m].mean()),
                }
            )
    return out
