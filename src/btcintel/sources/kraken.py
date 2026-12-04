"""
Kraken XBT/USD spot.

Verified live on 2026-12-04 from a US location (HTTP 200, unauthenticated):

  GET https://api.kraken.com/0/public/Trades?pair=XBTUSD&count=3
    {"error":[],"result":{"XXBTZUSD":[
       ["48704.50000","0.05606000",1796413872.7605507,"s","l","",119786465]],
     "last":"1796413872760550780"}}

Row layout: [price, volume, time, side, order_type, misc, trade_id]
  side: "b" = taker bought, "s" = taker sold
  order_type: "l" = limit, "m" = market

Kraken is the only verified venue whose REST trade endpoint returns a
pagination cursor (`last`). Feeding that cursor back means the tape can be
walked with no gaps, so Kraken supports a genuinely complete REST-based CVD
while Coinbase and Hyperliquid require WebSockets. That makes it the
independent cross-check on the WebSocket-derived numbers.

The cursor is nanoseconds-since-epoch as a string. It is kept as a string and
never coerced to float, which would lose precision and silently re-read or
skip trades.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # httpx is only needed by the deployed collector
    import httpx

from ..aggregate import Trade
from ..records import ContractType, Observation, Quality, Source, insufficient
from ..units import Unit

REST_URL = "https://api.kraken.com/0/public"
PAIR = "XBTUSD"
SYMBOL = "XBT/USD"

#: Kraken returns at most this many trades per call.
MAX_TRADES_PER_CALL = 1000


class KrakenTapeReader:
    """
    Gap-free trade reader driven by Kraken's `last` cursor.

    First call starts at the present. Each subsequent call resumes exactly
    where the previous one stopped, so no trade is read twice or missed, which
    is what lets this tape back a trustworthy CVD.
    """

    def __init__(self) -> None:
        self.cursor: str | None = None
        self.calls = 0
        self.trades_seen = 0
        #: True once a call returns the per-call maximum, meaning we are
        #: behind the tape and may still be catching up.
        self.behind = False

    async def poll(self, client: "httpx.AsyncClient") -> tuple[list[Trade], dict]:
        params: dict[str, object] = {"pair": PAIR, "count": MAX_TRADES_PER_CALL}
        if self.cursor:
            params["since"] = self.cursor

        r = await client.get(f"{REST_URL}/Trades", params=params, timeout=20.0)
        r.raise_for_status()
        payload = r.json()

        errors = payload.get("error") or []
        if errors:
            raise RuntimeError(f"kraken error: {errors}")

        result = payload.get("result") or {}
        new_cursor = result.get("last")
        rows: list = []
        for key, val in result.items():
            if key != "last" and isinstance(val, list):
                rows = val
                break

        trades: list[Trade] = []
        for row in rows:
            try:
                trades.append(
                    Trade(
                        ts=datetime.fromtimestamp(float(row[2]), tz=timezone.utc),
                        price_usd=float(row[0]),
                        size_btc=float(row[1]),
                        side="buy" if row[3] == "b" else "sell",
                        trade_id=str(row[6]) if len(row) > 6 else "",
                    )
                )
            except (IndexError, ValueError, TypeError):
                continue

        first_call = self.cursor is None
        self.cursor = new_cursor or self.cursor
        self.calls += 1
        self.trades_seen += len(trades)
        self.behind = len(rows) >= MAX_TRADES_PER_CALL

        return trades, {
            "returned": len(trades),
            "cursor": self.cursor,
            "continuous": not first_call,
            "possibly_behind": self.behind,
            "note": (
                "first call establishes the cursor; coverage starts after it"
                if first_call
                else "resumed from previous cursor, no gap"
            ),
        }


async def fetch_quote(client: "httpx.AsyncClient") -> list[Observation]:
    """Fetch the XBT/USD and XBT/USDT quotes.

    The USDT quote is the only US-accessible leg available for a
    Coinbase-premium proxy now that Binance is geo-blocked. It is recorded as
    a plain observation; naming it a premium is a decision for the analysis
    layer, not this collector.
    """
    observed_at = datetime.now(timezone.utc)
    out: list[Observation] = []
    for pair, metric in (("XBTUSD", "spot_last_usd"), ("XBTUSDT", "spot_last_usdt")):
        try:
            r = await client.get(f"{REST_URL}/Ticker", params={"pair": pair}, timeout=15.0)
            r.raise_for_status()
            payload = r.json()
            if payload.get("error"):
                raise RuntimeError(str(payload["error"]))
            result = payload["result"]
            book = next(iter(result.values()))
            last = float(book["c"][0])
        except Exception as e:
            out.append(
                insufficient(
                    metric=metric,
                    unit=Unit.PRICE_USD,
                    source=Source.KRAKEN,
                    symbol=pair,
                    contract_type=ContractType.SPOT,
                    note=f"ticker {pair} failed: {type(e).__name__}: {e}"[:200],
                    observed_at=observed_at,
                )
            )
            continue
        out.append(
            Observation(
                metric=metric,
                value=last,
                unit=Unit.PRICE_USD,
                source=Source.KRAKEN,
                symbol=pair,
                contract_type=ContractType.SPOT,
                observed_at=observed_at,
                quality=Quality.OK,
                meta={"endpoint": "GET /0/public/Ticker", "quote_currency":
                      "USD" if pair.endswith("USD") else "USDT"},
            )
        )
    return out


def parse_trade_rows(rows: list) -> list[Trade]:
    """Pure parser for Kraken trade rows, exposed for testing."""
    out: list[Trade] = []
    for row in rows:
        try:
            out.append(
                Trade(
                    ts=datetime.fromtimestamp(float(row[2]), tz=timezone.utc),
                    price_usd=float(row[0]),
                    size_btc=float(row[1]),
                    side="buy" if row[3] == "b" else "sell",
                    trade_id=str(row[6]) if len(row) > 6 else "",
                )
            )
        except (IndexError, ValueError, TypeError):
            continue
    return out
