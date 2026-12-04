"""
API accessibility probe.

Hits every candidate endpoint once and reports what actually came back:
status, latency, rate-limit headers, a response sample and which required
fields are present. Each check carries the result observed on 2026-12-04 from
a US residential connection, so running this on Render immediately shows
where the hosting environment differs.

Nothing in this module infers availability from documentation.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import datetime, timezone
from typing import Any

import httpx

UA = {"User-Agent": "btcintel/0.1 (accessibility-probe)"}
TIMEOUT = httpx.Timeout(15.0, connect=10.0)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _sample(obj: Any, limit: int = 300) -> str:
    try:
        s = obj if isinstance(obj, str) else json.dumps(obj)
    except (TypeError, ValueError):
        s = str(obj)
    return s[:limit]


async def _hit(
    client: httpx.AsyncClient,
    name: str,
    method: str,
    url: str,
    *,
    expected: int,
    baseline: str,
    want: list[str] | None = None,
    json_body: dict | None = None,
    params: dict | None = None,
    headers: dict | None = None,
) -> dict:
    t0 = time.perf_counter()
    rec: dict[str, Any] = {
        "name": name,
        "url": url,
        "method": method,
        "expected_status": expected,
        "baseline_2026_12_04_us": baseline,
        "checked_at": _now_iso(),
    }
    try:
        r = await client.request(
            method, url, json=json_body, params=params, headers=headers
        )
        rec["http_status"] = r.status_code
        rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        rl = {
            k: v for k, v in r.headers.items()
            if "ratelimit" in k.lower() or k.lower() == "retry-after"
        }
        if rl:
            rec["rate_limit_headers"] = rl
        try:
            body = r.json()
            rec["body_sample"] = _sample(body)
            if want:
                flat = json.dumps(body)
                rec["fields_present"] = {f: (f'"{f}"' in flat) for f in want}
                rec["missing_fields"] = [
                    f for f in want if f'"{f}"' not in flat
                ]
        except ValueError:
            rec["body_sample"] = _sample(r.text)
        rec["ok"] = 200 <= r.status_code < 300
        rec["matches_baseline"] = r.status_code == expected
    except Exception as e:
        rec["ok"] = False
        rec["matches_baseline"] = False
        rec["error"] = f"{type(e).__name__}: {e}"[:250]
        rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return rec


async def probe_all() -> dict:
    key = os.getenv("COINALYZE_API_KEY", "").strip()
    now_s = int(time.time())
    now_ms = now_s * 1000

    async with httpx.AsyncClient(
        timeout=TIMEOUT, headers=UA, follow_redirects=True
    ) as c:
        checks = await asyncio.gather(
            # ---- adopted sources -------------------------------------
            _hit(c, "coinbase.ticker", "GET",
                 "https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/ticker",
                 params={"limit": 100}, expected=200,
                 baseline="200; capped at 100 trades = 0.77s of tape",
                 want=["trades", "side", "price", "size", "time", "best_bid", "best_ask"]),
            _hit(c, "coinbase.candles", "GET",
                 "https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/candles",
                 params={"start": str(now_s - 3600), "end": str(now_s),
                         "granularity": "ONE_MINUTE"},
                 expected=200, baseline="not verified on 2026-12-04",
                 want=["start", "open", "high", "low", "close", "volume"]),
            _hit(c, "kraken.trades", "GET",
                 "https://api.kraken.com/0/public/Trades",
                 params={"pair": "XBTUSD", "count": 100}, expected=200,
                 baseline="200; returns `last` cursor for gap-free paging",
                 want=["result", "last"]),
            _hit(c, "kraken.ticker_usdt", "GET",
                 "https://api.kraken.com/0/public/Ticker",
                 params={"pair": "XBTUSDT"}, expected=200,
                 baseline="not verified on 2026-12-04"),
            _hit(c, "hyperliquid.meta_and_ctxs", "POST",
                 "https://api.hyperliquid.xyz/info",
                 json_body={"type": "metaAndAssetCtxs"}, expected=200,
                 baseline="200; openInterest 49363.76 BTC, funding 0.0000125/hr",
                 want=["funding", "openInterest", "markPx", "oraclePx",
                       "premium", "dayBaseVlm", "universe"]),
            _hit(c, "hyperliquid.candles", "POST",
                 "https://api.hyperliquid.xyz/info",
                 json_body={"type": "candleSnapshot",
                            "req": {"coin": "BTC", "interval": "15m",
                                    "startTime": now_ms - 4 * 3_600_000,
                                    "endTime": now_ms}},
                 expected=200, baseline="200; 17 candles with t/T/o/h/l/c/v/n",
                 want=["t", "o", "h", "l", "c", "v", "n"]),
            _hit(c, "hyperliquid.recent_trades", "POST",
                 "https://api.hyperliquid.xyz/info",
                 json_body={"type": "recentTrades", "coin": "BTC"},
                 expected=200,
                 baseline="200; only 10 trades = 0.49s of tape, unusable for CVD",
                 want=["side", "px", "sz", "time"]),
            _hit(c, "coinalyze.exchanges", "GET",
                 "https://api.coinalyze.net/v1/exchanges",
                 headers={"api_key": key} if key else None,
                 expected=200 if key else 401,
                 baseline="401 Invalid/Missing API key (no key configured)"),
            _hit(c, "coinalyze.liquidation_history", "GET",
                 "https://api.coinalyze.net/v1/liquidation-history",
                 headers={"api_key": key} if key else None,
                 params={"symbols": "BTCUSDT_PERP.A", "interval": "5min",
                         "from": now_s - 7200, "to": now_s,
                         "convert_to_usd": "true"},
                 expected=200 if key else 401,
                 baseline="401 without a key; the only verified liquidation route"),

            # ---- geo-restricted, checked to document the block -------
            _hit(c, "binance.spot_ticker", "GET",
                 "https://api.binance.com/api/v3/ticker/price",
                 params={"symbol": "BTCUSDT"}, expected=451,
                 baseline="451 restricted location (terms: b. Eligibility)"),
            _hit(c, "binance.fapi_open_interest", "GET",
                 "https://fapi.binance.com/fapi/v1/openInterest",
                 params={"symbol": "BTCUSDT"}, expected=451,
                 baseline="assumed 451; not separately verified"),
            _hit(c, "bybit.tickers", "GET",
                 "https://api.bybit.com/v5/market/tickers",
                 params={"category": "linear", "symbol": "BTCUSDT"}, expected=200,
                 baseline="not adopted; US-person eligibility restrictions"),
        )

    reachable = [c_["name"] for c_ in checks if c_.get("ok")]
    unexpected = [
        {
            "name": c_["name"],
            "expected": c_["expected_status"],
            "got": c_.get("http_status"),
            "baseline": c_["baseline_2026_12_04_us"],
            "detail": (c_.get("body_sample") or c_.get("error", ""))[:160],
        }
        for c_ in checks
        if not c_.get("matches_baseline")
    ]

    return {
        "probe_run_at_utc": _now_iso(),
        "environment": {
            "render_region": os.getenv("RENDER_REGION", "unknown"),
            "render_service": os.getenv("RENDER_SERVICE_NAME", "local"),
            "render_commit": os.getenv("RENDER_GIT_COMMIT", "unknown")[:8],
        },
        "coinalyze_key_present": bool(key),
        "summary": {
            "total_checks": len(checks),
            "reachable": len(reachable),
            "reachable_names": reachable,
            "differs_from_baseline": unexpected,
        },
        "checks": checks,
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(probe_all()), indent=2))
