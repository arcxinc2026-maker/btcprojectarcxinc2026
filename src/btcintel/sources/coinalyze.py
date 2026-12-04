"""
Coinalyze: cross-venue aggregates, and the only verified route to liquidations.

Verified live on 2026-12-04 from a US location:

  GET https://api.coinalyze.net/v1/exchanges   -> HTTP 401
    {"message":"Invalid/Missing API key"}

So the host is reachable from the US and the service needs a free API key.
Until COINALYZE_API_KEY is set, every function here returns explicit
INSUFFICIENT observations rather than silently omitting the metric. A missing
liquidation feed is a fact the analysis layer must be able to see.

Why this source matters: Binance and Bybit expose liquidations only over
WebSocket and are geo-blocked for US persons, and the US-accessible venues
publish no liquidation history. Coinalyze is the remaining free option.

Units discipline: liquidation figures are requested with convert_to_usd=true
and recorded as USD. Coinalyze open interest is a cross-venue aggregate and
is NOT BTC-denominated; BTC-denominated OI comes from Hyperliquid, which
reports it natively. The two are never summed.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # httpx is only needed by the deployed collector
    import httpx

from ..records import ContractType, Observation, Quality, Source, insufficient
from ..units import Unit

BASE = "https://api.coinalyze.net/v1"

#: Aggregated BTC perpetual symbol. Confirm against /v1/future-markets on
#: first run rather than assuming it is stable.
DEFAULT_SYMBOL = "BTCUSDT_PERP.A"

#: Free tier documented limit. Kept well under by the collector's cadence.
RATE_LIMIT_PER_MIN = 40


def api_key() -> str:
    return os.getenv("COINALYZE_API_KEY", "").strip()


def _no_key(metric: str, unit: Unit, symbol: str, endpoint: str) -> Observation:
    return insufficient(
        metric=metric,
        unit=unit,
        source=Source.COINALYZE,
        symbol=symbol,
        contract_type=ContractType.AGGREGATE,
        note="COINALYZE_API_KEY not set; endpoint returns 401 without it",
        endpoint=endpoint,
    )


def _headers() -> dict:
    return {"api_key": api_key()}


async def fetch_liquidations(
    client: "httpx.AsyncClient",
    *,
    symbol: str = DEFAULT_SYMBOL,
    interval: str = "5min",
    lookback_seconds: int = 7200,
) -> list[Observation]:
    """
    Fetch long and short liquidations, in USD.

    Response shape (per Coinalyze docs):
      [{"symbol": "...", "history": [{"t": <epoch_s>, "l": <long>, "s": <short>}]}]
    where `l` is long liquidations and `s` is short liquidations.
    """
    endpoint = "GET /v1/liquidation-history"
    if not api_key():
        return [
            _no_key("liquidations_long", Unit.USD, symbol, endpoint),
            _no_key("liquidations_short", Unit.USD, symbol, endpoint),
        ]

    now = datetime.now(timezone.utc)
    try:
        r = await client.get(
            f"{BASE}/liquidation-history",
            headers=_headers(),
            params={
                "symbols": symbol,
                "interval": interval,
                "from": int(now.timestamp()) - lookback_seconds,
                "to": int(now.timestamp()),
                "convert_to_usd": "true",
            },
            timeout=20.0,
        )
        r.raise_for_status()
        payload = r.json()
    except Exception as e:
        note = f"{endpoint} failed: {type(e).__name__}: {e}"[:200]
        return [
            insufficient(
                metric=m,
                unit=Unit.USD,
                source=Source.COINALYZE,
                symbol=symbol,
                contract_type=ContractType.AGGREGATE,
                note=note,
                observed_at=now,
                endpoint=endpoint,
            )
            for m in ("liquidations_long", "liquidations_short")
        ]

    out: list[Observation] = []
    bucket_seconds = {"1min": 60, "5min": 300, "15min": 900, "1hour": 3600}.get(
        interval, 300
    )
    for series in payload or []:
        sym = series.get("symbol", symbol)
        for point in series.get("history", []) or []:
            try:
                start = datetime.fromtimestamp(int(point["t"]), tz=timezone.utc)
            except (KeyError, ValueError, TypeError):
                continue
            end = datetime.fromtimestamp(
                start.timestamp() + bucket_seconds, tz=timezone.utc
            )
            base = dict(
                unit=Unit.USD,
                source=Source.COINALYZE,
                symbol=sym,
                contract_type=ContractType.AGGREGATE,
                observed_at=end,
                window_start=start,
                window_end=end,
                quality=Quality.PARTIAL,
                quality_note="cross-venue aggregate; venue coverage set by Coinalyze",
                meta={"interval": interval, "converted_to_usd": True},
            )
            if "l" in point:
                out.append(
                    Observation(metric="liquidations_long", value=float(point["l"]), **base)
                )
            if "s" in point:
                out.append(
                    Observation(metric="liquidations_short", value=float(point["s"]), **base)
                )
    return out


async def fetch_open_interest(
    client: "httpx.AsyncClient", *, symbol: str = DEFAULT_SYMBOL
) -> list[Observation]:
    """
    Fetch aggregated open interest in USD.

    This is a cross-venue aggregate and is deliberately kept distinct from
    Hyperliquid's BTC-native OI. Converting between them requires an explicit
    price and is the analysis layer's decision, not a collector default.
    """
    endpoint = "GET /v1/open-interest"
    if not api_key():
        return [_no_key("open_interest_aggregate", Unit.USD, symbol, endpoint)]

    now = datetime.now(timezone.utc)
    try:
        r = await client.get(
            f"{BASE}/open-interest",
            headers=_headers(),
            params={"symbols": symbol, "convert_to_usd": "true"},
            timeout=20.0,
        )
        r.raise_for_status()
        payload = r.json()
    except Exception as e:
        return [
            insufficient(
                metric="open_interest_aggregate",
                unit=Unit.USD,
                source=Source.COINALYZE,
                symbol=symbol,
                contract_type=ContractType.AGGREGATE,
                note=f"{endpoint} failed: {type(e).__name__}: {e}"[:200],
                observed_at=now,
                endpoint=endpoint,
            )
        ]

    out: list[Observation] = []
    for item in payload or []:
        try:
            out.append(
                Observation(
                    metric="open_interest_aggregate",
                    value=float(item["value"]),
                    unit=Unit.USD,
                    source=Source.COINALYZE,
                    symbol=item.get("symbol", symbol),
                    contract_type=ContractType.AGGREGATE,
                    observed_at=datetime.fromtimestamp(
                        int(item.get("update", now.timestamp() * 1000)) / 1000,
                        tz=timezone.utc,
                    ),
                    quality=Quality.PARTIAL,
                    quality_note="cross-venue aggregate in USD, not BTC-denominated",
                    meta={"endpoint": endpoint, "converted_to_usd": True},
                )
            )
        except (KeyError, ValueError, TypeError):
            continue
    return out


async def check_access(client: "httpx.AsyncClient") -> dict:
    """Confirm the key works and report which markets are visible."""
    if not api_key():
        return {"configured": False, "reason": "COINALYZE_API_KEY not set"}
    try:
        r = await client.get(f"{BASE}/exchanges", headers=_headers(), timeout=15.0)
        return {
            "configured": True,
            "http_status": r.status_code,
            "authorized": r.status_code == 200,
            "sample": str(r.json())[:300] if r.status_code == 200 else r.text[:200],
            "rate_limit_per_min": RATE_LIMIT_PER_MIN,
        }
    except Exception as e:
        return {"configured": True, "error": f"{type(e).__name__}: {e}"[:200]}
