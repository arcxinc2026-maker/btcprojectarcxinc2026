"""
Hyperliquid BTC-PERP.

Verified live on 2026-12-04 from a US location (HTTP 200, unauthenticated):

  POST /info {"type":"metaAndAssetCtxs"} -> BTC context
    {"funding":"0.0000125","openInterest":"49363.76034","prevDayPx":"51334.0",
     "dayNtlVlm":"9965045768.62","premium":"-0.0005308693","oraclePx":"48787.9",
     "markPx":"48758.3","midPx":"48761.5","dayBaseVlm":"193197.76054"}

  POST /info {"type":"candleSnapshot","req":{...}} -> OHLCV with t/T/o/h/l/c/v/n
  POST /info {"type":"recentTrades","coin":"BTC"} -> side "B"/"A", sz in BTC

Two facts about this venue drive the code below:

1. `openInterest` is already BTC-denominated. No notional conversion, and no
   contract-size ambiguity. This is why Hyperliquid is the OI source.
2. Funding is charged HOURLY, not every 8 hours like Binance and Bybit. The
   raw rate is therefore not comparable to published 8h thresholds, so it is
   tagged RATE_PER_HOUR and annualized before any cross-venue comparison.

`recentTrades` returned only 10 trades (0.49s of tape), so CVD comes from the
WebSocket feed, never from polling this endpoint.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # httpx is only needed by the deployed collector
    import httpx

from ..aggregate import Trade
from ..records import ContractType, Observation, Quality, Source, insufficient
from ..units import Unit

REST_URL = "https://api.hyperliquid.xyz/info"
WS_URL = "wss://api.hyperliquid.xyz/ws"
COIN = "BTC"
SYMBOL = "BTC-PERP"

#: Hyperliquid interval strings for the timeframes the brief asks for.
INTERVALS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def _utc(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


async def _post(client: "httpx.AsyncClient", body: dict):
    r = await client.post(REST_URL, json=body, timeout=15.0)
    r.raise_for_status()
    return r.json()


async def fetch_context(client: "httpx.AsyncClient") -> list[Observation]:
    """Poll OI, funding, premium, mark/oracle price and 24h volume."""
    observed_at = datetime.now(timezone.utc)
    try:
        meta, ctxs = await _post(client, {"type": "metaAndAssetCtxs"})
        idx = next(
            i for i, u in enumerate(meta["universe"]) if u["name"] == COIN
        )
        c = ctxs[idx]
    except Exception as e:
        return [
            insufficient(
                metric=m,
                unit=u,
                source=Source.HYPERLIQUID,
                symbol=SYMBOL,
                contract_type=ContractType.PERPETUAL,
                note=f"metaAndAssetCtxs failed: {type(e).__name__}: {e}"[:200],
                observed_at=observed_at,
                endpoint="POST /info metaAndAssetCtxs",
            )
            for m, u in (
                ("open_interest", Unit.BTC),
                ("funding_rate", Unit.RATE_PER_HOUR),
                ("mark_price", Unit.PRICE_USD),
            )
        ]

    def obs(metric: str, value, unit: Unit, **meta_kw) -> Observation:
        return Observation(
            metric=metric,
            value=float(value),
            unit=unit,
            source=Source.HYPERLIQUID,
            symbol=SYMBOL,
            contract_type=ContractType.PERPETUAL,
            observed_at=observed_at,
            quality=Quality.OK,
            meta={"endpoint": "POST /info metaAndAssetCtxs", **meta_kw},
        )

    return [
        # Natively BTC-denominated: the whole reason this venue is the OI source.
        obs("open_interest", c["openInterest"], Unit.BTC, denomination="BTC_native"),
        obs(
            "funding_rate",
            c["funding"],
            Unit.RATE_PER_HOUR,
            funding_interval_hours=1,
            caution="hourly venue; not comparable to 8h conventions unadjusted",
        ),
        obs("premium", c["premium"], Unit.RATIO),
        obs("mark_price", c["markPx"], Unit.PRICE_USD),
        obs("oracle_price", c["oraclePx"], Unit.PRICE_USD),
        obs("mid_price", c["midPx"], Unit.PRICE_USD),
        obs("prev_day_price", c["prevDayPx"], Unit.PRICE_USD),
        obs("volume_24h", c["dayBaseVlm"], Unit.BTC),
        obs("notional_volume_24h", c["dayNtlVlm"], Unit.USD),
    ]


async def fetch_candles(
    client: "httpx.AsyncClient", interval: str, start_ms: int, end_ms: int
) -> list[Observation]:
    """Fetch completed candles. The newest candle is skipped while still open."""
    observed_at = datetime.now(timezone.utc)
    try:
        raw = await _post(
            client,
            {
                "type": "candleSnapshot",
                "req": {
                    "coin": COIN,
                    "interval": interval,
                    "startTime": start_ms,
                    "endTime": end_ms,
                },
            },
        )
    except Exception as e:
        return [
            insufficient(
                metric=f"candle_{interval}_close",
                unit=Unit.PRICE_USD,
                source=Source.HYPERLIQUID,
                symbol=SYMBOL,
                contract_type=ContractType.PERPETUAL,
                note=f"candleSnapshot {interval} failed: {type(e).__name__}"[:200],
                observed_at=observed_at,
            )
        ]

    now_ms = int(observed_at.timestamp() * 1000)
    out: list[Observation] = []
    for k in raw:
        window_end = _utc(k["T"] + 1)
        if k["T"] >= now_ms:
            continue  # candle still forming; structural rules need closed candles
        base = dict(
            source=Source.HYPERLIQUID,
            symbol=SYMBOL,
            contract_type=ContractType.PERPETUAL,
            observed_at=window_end,
            window_start=_utc(k["t"]),
            window_end=window_end,
            quality=Quality.OK,
            meta={"interval": interval, "trades": k.get("n"), "closed": True},
        )
        for field, unit, key in (
            ("open", Unit.PRICE_USD, "o"),
            ("high", Unit.PRICE_USD, "h"),
            ("low", Unit.PRICE_USD, "l"),
            ("close", Unit.PRICE_USD, "c"),
            ("volume", Unit.BTC, "v"),
        ):
            out.append(
                Observation(
                    metric=f"candle_{interval}_{field}",
                    value=float(k[key]),
                    unit=unit,
                    **base,
                )
            )
    return out


def parse_ws_trades(message: str) -> list[Trade]:
    """
    Parse a Hyperliquid WS `trades` payload into normalized Trades.

    Side encoding: "B" means the taker bought (aggressed the offer), "A"
    means the taker sold. Sizes are in BTC.
    """
    try:
        payload = json.loads(message)
    except (ValueError, TypeError):
        return []
    if payload.get("channel") != "trades":
        return []
    out: list[Trade] = []
    for t in payload.get("data", []) or []:
        try:
            out.append(
                Trade(
                    ts=_utc(int(t["time"])),
                    price_usd=float(t["px"]),
                    size_btc=float(t["sz"]),
                    side="buy" if t["side"] == "B" else "sell",
                    trade_id=str(t.get("tid", "")),
                )
            )
        except (KeyError, ValueError, TypeError):
            continue  # a malformed tick must not kill the feed
    return out


def ws_subscribe_message() -> str:
    return json.dumps(
        {"method": "subscribe", "subscription": {"type": "trades", "coin": COIN}}
    )
