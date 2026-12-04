"""
Coinbase BTC-USD spot.

Verified live on 2026-12-04 from a US location (HTTP 200, unauthenticated):

  GET https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/ticker
    {"trades":[{"trade_id":"1162572079","price":"48716.31","size":"0.00000004",
     "time":"2026-12-04T19:50:27.880094Z","side":"BUY"}],
     "best_bid":"48715.39","best_ask":"48715.4"}

Measured limitation: this endpoint returned 100 trades for `limit=1000`,
covering 0.77 seconds of tape. It is therefore used for the quote and as a
cross-check on the WebSocket tape, never as the CVD source.

CVD comes from the Coinbase Exchange WebSocket `matches` channel
(wss://ws-feed.exchange.coinbase.com), which is public and unauthenticated.

IMPORTANT, and the easiest way to get spot CVD backwards: in the Exchange
`match` payload, `side` is the side of the MAKER order, not the taker. A
match with side "sell" means a resting sell order was hit, so the TAKER was
buying. We invert it below. The REST endpoint above is the opposite: its
`side` is already the taker's. `validate_taker_convention` exists to prove
this empirically once the collector runs, rather than trusting either doc.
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

REST_BASE = "https://api.coinbase.com/api/v3/brokerage/market"
WS_URL = "wss://ws-feed.exchange.coinbase.com"
PRODUCT = "BTC-USD"
SYMBOL = "BTC-USD"

#: Documented maximum trades returned by the ticker endpoint, measured.
TICKER_TRADE_CAP = 100


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


async def fetch_quote(client: "httpx.AsyncClient") -> list[Observation]:
    """Fetch best bid/ask and mid. Cheap, and the spot price reference."""
    observed_at = datetime.now(timezone.utc)
    try:
        r = await client.get(
            f"{REST_BASE}/products/{PRODUCT}/ticker",
            params={"limit": 1},
            timeout=15.0,
        )
        r.raise_for_status()
        d = r.json()
        bid, ask = float(d["best_bid"]), float(d["best_ask"])
    except Exception as e:
        return [
            insufficient(
                metric="spot_mid_price",
                unit=Unit.PRICE_USD,
                source=Source.COINBASE,
                symbol=SYMBOL,
                contract_type=ContractType.SPOT,
                note=f"ticker failed: {type(e).__name__}: {e}"[:200],
                observed_at=observed_at,
            )
        ]

    def obs(metric: str, value: float) -> Observation:
        return Observation(
            metric=metric,
            value=value,
            unit=Unit.PRICE_USD,
            source=Source.COINBASE,
            symbol=SYMBOL,
            contract_type=ContractType.SPOT,
            observed_at=observed_at,
            quality=Quality.OK,
            meta={"endpoint": f"GET /products/{PRODUCT}/ticker"},
        )

    out = [obs("spot_bid", bid), obs("spot_ask", ask), obs("spot_mid_price", (bid + ask) / 2)]
    if ask > 0:
        out.append(
            Observation(
                metric="spot_spread_bps",
                value=(ask - bid) / ((ask + bid) / 2) * 10_000,
                unit=Unit.RATIO,
                source=Source.COINBASE,
                symbol=SYMBOL,
                contract_type=ContractType.SPOT,
                observed_at=observed_at,
                quality=Quality.OK,
                meta={"note": "basis points of mid"},
            )
        )
    return out


async def fetch_recent_trades(
    client: "httpx.AsyncClient", limit: int = 100
) -> tuple[list[Trade], dict]:
    """
    Fetch the recent trade sample, with its taker sides already correct.

    Returns the trades and a coverage report. The report is the point: it
    records how little tape this actually represents, so no caller can
    mistake it for a complete bucket.
    """
    r = await client.get(
        f"{REST_BASE}/products/{PRODUCT}/ticker",
        params={"limit": limit},
        timeout=15.0,
    )
    r.raise_for_status()
    raw = r.json().get("trades", []) or []

    trades: list[Trade] = []
    for t in raw:
        try:
            trades.append(
                Trade(
                    ts=_parse_iso(t["time"]),
                    price_usd=float(t["price"]),
                    size_btc=float(t["size"]),
                    # REST: `side` is already the taker's side.
                    side="buy" if t["side"].upper() == "BUY" else "sell",
                    trade_id=str(t.get("trade_id", "")),
                )
            )
        except (KeyError, ValueError, TypeError):
            continue

    stamps = sorted(t.ts for t in trades)
    span = (stamps[-1] - stamps[0]).total_seconds() if len(stamps) > 1 else 0.0
    return trades, {
        "requested": limit,
        "returned": len(trades),
        "capped_at": TICKER_TRADE_CAP,
        "tape_span_seconds": round(span, 3),
        "sufficient_for_cvd": False,
        "reason": "endpoint caps the sample far below one bucket of tape",
    }


async def fetch_candles(
    client: "httpx.AsyncClient", granularity: str, start_s: int, end_s: int
) -> list[Observation]:
    """Fetch spot candles. `granularity` is a Coinbase enum, e.g. ONE_MINUTE."""
    observed_at = datetime.now(timezone.utc)
    try:
        r = await client.get(
            f"{REST_BASE}/products/{PRODUCT}/candles",
            params={"start": str(start_s), "end": str(end_s), "granularity": granularity},
            timeout=20.0,
        )
        r.raise_for_status()
        candles = r.json().get("candles", []) or []
    except Exception as e:
        return [
            insufficient(
                metric=f"spot_candle_{granularity}_close",
                unit=Unit.PRICE_USD,
                source=Source.COINBASE,
                symbol=SYMBOL,
                contract_type=ContractType.SPOT,
                note=f"candles failed: {type(e).__name__}: {e}"[:200],
                observed_at=observed_at,
            )
        ]

    out: list[Observation] = []
    for c in candles:
        try:
            start = datetime.fromtimestamp(int(c["start"]), tz=timezone.utc)
        except (KeyError, ValueError, TypeError):
            continue
        base = dict(
            source=Source.COINBASE,
            symbol=SYMBOL,
            contract_type=ContractType.SPOT,
            observed_at=start,
            window_start=start,
            quality=Quality.OK,
            meta={"granularity": granularity},
        )
        for field, unit in (
            ("open", Unit.PRICE_USD),
            ("high", Unit.PRICE_USD),
            ("low", Unit.PRICE_USD),
            ("close", Unit.PRICE_USD),
            ("volume", Unit.BTC),
        ):
            if field in c:
                out.append(
                    Observation(
                        metric=f"spot_candle_{granularity}_{field}",
                        value=float(c[field]),
                        unit=unit,
                        **base,
                    )
                )
    return out


def parse_ws_match(message: str) -> list[Trade]:
    """
    Parse a Coinbase Exchange `match` (or `last_match`) frame.

    The maker/taker inversion lives here and nowhere else.
    """
    try:
        d = json.loads(message)
    except (ValueError, TypeError):
        return []
    if d.get("type") not in ("match", "last_match"):
        return []
    try:
        maker_side = str(d["side"]).lower()
        if maker_side not in ("buy", "sell"):
            return []
        # Maker sold  -> the aggressor bought.
        # Maker bought -> the aggressor sold.
        taker_side = "buy" if maker_side == "sell" else "sell"
        return [
            Trade(
                ts=_parse_iso(d["time"]),
                price_usd=float(d["price"]),
                size_btc=float(d["size"]),
                side=taker_side,
                trade_id=str(d.get("trade_id", "")),
            )
        ]
    except (KeyError, ValueError, TypeError):
        return []


def ws_subscribe_message() -> str:
    return json.dumps(
        {"type": "subscribe", "product_ids": [PRODUCT], "channels": ["matches"]}
    )


def validate_taker_convention(
    ws_trades: list[Trade], rest_trades: list[Trade]
) -> dict:
    """
    Prove the maker/taker inversion empirically instead of trusting the docs.

    Both lists should describe the same trades over an overlapping window.
    Matching on trade_id, the taker sides must agree. If they disagree on
    most overlapping trades, the inversion in parse_ws_match is wrong and
    spot CVD would carry the opposite sign.
    """
    rest_by_id = {t.trade_id: t for t in rest_trades if t.trade_id}
    agree = disagree = 0
    for w in ws_trades:
        r = rest_by_id.get(w.trade_id)
        if r is None:
            continue
        if r.side == w.side:
            agree += 1
        else:
            disagree += 1
    overlap = agree + disagree
    return {
        "overlapping_trades": overlap,
        "sides_agree": agree,
        "sides_disagree": disagree,
        "inversion_correct": (agree > disagree) if overlap else None,
        "verdict": (
            "insufficient overlap to decide"
            if overlap < 10
            else ("inversion confirmed" if agree > disagree else "INVERSION WRONG")
        ),
    }
