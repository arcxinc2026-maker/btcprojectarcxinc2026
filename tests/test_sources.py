"""
Tests for the source parsers, using the exact payload shapes captured from
the live APIs on 2026-12-04. These run without network access.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from btcintel.aggregate import Trade
from btcintel.records import Quality, Source
from btcintel.sources import coinalyze, kraken
from btcintel.sources import coinbase as cb
from btcintel.sources import hyperliquid as hl
from btcintel.units import Unit, annualize_funding

UTC = timezone.utc


# ---- Hyperliquid ---------------------------------------------------------

#: Captured live from POST /info {"type":"trades"} subscription shape.
HL_WS_FRAME = json.dumps(
    {
        "channel": "trades",
        "data": [
            {
                "coin": "BTC", "side": "B", "px": "48844.0", "sz": "0.03024",
                "time": 1796413854512, "tid": 1051192728740806,
            },
            {
                "coin": "BTC", "side": "A", "px": "48840.0", "sz": "1.5",
                "time": 1796413854600, "tid": 2,
            },
        ],
    }
)


def test_hyperliquid_ws_trades_parse_with_correct_sides():
    trades = hl.parse_ws_trades(HL_WS_FRAME)
    assert len(trades) == 2
    buy, sell = trades
    assert buy.side == "buy" and buy.size_btc == pytest.approx(0.03024)
    assert sell.side == "sell" and sell.signed_size == pytest.approx(-1.5)
    assert buy.ts == datetime(2026, 12, 4, 19, 50, 54, 512_000, tzinfo=UTC)


def test_hyperliquid_ignores_other_channels():
    assert hl.parse_ws_trades(json.dumps({"channel": "l2Book", "data": {}})) == []


def test_hyperliquid_tolerates_garbage_without_raising():
    assert hl.parse_ws_trades("not json") == []
    assert hl.parse_ws_trades(json.dumps({"channel": "trades", "data": None})) == []
    bad = json.dumps({"channel": "trades", "data": [{"side": "B"}]})
    assert hl.parse_ws_trades(bad) == []  # missing fields skipped, no crash


def test_hyperliquid_skips_bad_tick_but_keeps_good_one():
    frame = json.dumps(
        {
            "channel": "trades",
            "data": [
                {"coin": "BTC", "side": "B", "px": "bad", "sz": "1", "time": 1796413854512},
                {"coin": "BTC", "side": "B", "px": "48000", "sz": "2", "time": 1796413854512},
            ],
        }
    )
    trades = hl.parse_ws_trades(frame)
    assert len(trades) == 1
    assert trades[0].size_btc == pytest.approx(2.0)


def test_hyperliquid_subscribe_message_shape():
    msg = json.loads(hl.ws_subscribe_message())
    assert msg["method"] == "subscribe"
    assert msg["subscription"] == {"type": "trades", "coin": "BTC"}


def test_hyperliquid_funding_is_tagged_hourly_and_annualizes_to_live_value():
    """
    Live value 0.0000125/hour annualizes to ~10.95%. Treating it as an 8-hour
    rate would report ~87.6%, an eightfold overstatement.
    """
    hourly = 0.0000125
    assert annualize_funding(hourly, Unit.RATE_PER_HOUR) * 100 == pytest.approx(10.95, abs=0.01)
    assert annualize_funding(hourly, Unit.RATE_PER_8H) * 100 == pytest.approx(1.37, abs=0.01)


# ---- Coinbase ------------------------------------------------------------

def _match(side: str, trade_id: str = "1162572079") -> str:
    return json.dumps(
        {
            "type": "match",
            "trade_id": trade_id,
            "side": side,                 # MAKER side on Coinbase Exchange
            "size": "0.01920875",
            "price": "48718.31",
            "product_id": "BTC-USD",
            "time": "2026-12-04T19:50:27.830232Z",
        }
    )


def test_coinbase_ws_inverts_maker_side_to_taker_side():
    """
    The single most dangerous sign error in this system. A resting SELL that
    gets hit means the aggressor BOUGHT.
    """
    assert cb.parse_ws_match(_match("sell"))[0].side == "buy"
    assert cb.parse_ws_match(_match("buy"))[0].side == "sell"


def test_coinbase_ws_parses_values_and_utc_time():
    t = cb.parse_ws_match(_match("sell"))[0]
    assert t.price_usd == pytest.approx(48_718.31)
    assert t.size_btc == pytest.approx(0.01920875)
    assert t.ts == datetime(2026, 12, 4, 19, 50, 27, 830_232, tzinfo=UTC)
    assert t.ts.tzinfo == UTC


def test_coinbase_ws_ignores_non_match_frames():
    assert cb.parse_ws_match(json.dumps({"type": "heartbeat"})) == []
    assert cb.parse_ws_match(json.dumps({"type": "match", "side": "nonsense"})) == []
    assert cb.parse_ws_match("{broken") == []


def test_coinbase_subscribe_message_shape():
    msg = json.loads(cb.ws_subscribe_message())
    assert msg["type"] == "subscribe"
    assert msg["product_ids"] == ["BTC-USD"]
    assert msg["channels"] == ["matches"]


def test_taker_convention_validator_confirms_agreement():
    ts = datetime(2026, 12, 4, 19, 50, 27, tzinfo=UTC)
    ws = [Trade(ts=ts, price_usd=48_000.0, size_btc=1.0, side="buy", trade_id=str(i))
          for i in range(12)]
    rest = [Trade(ts=ts, price_usd=48_000.0, size_btc=1.0, side="buy", trade_id=str(i))
            for i in range(12)]
    report = cb.validate_taker_convention(ws, rest)
    assert report["overlapping_trades"] == 12
    assert report["inversion_correct"] is True
    assert report["verdict"] == "inversion confirmed"


def test_taker_convention_validator_flags_a_wrong_inversion():
    ts = datetime(2026, 12, 4, 19, 50, 27, tzinfo=UTC)
    ws = [Trade(ts=ts, price_usd=48_000.0, size_btc=1.0, side="buy", trade_id=str(i))
          for i in range(12)]
    rest = [Trade(ts=ts, price_usd=48_000.0, size_btc=1.0, side="sell", trade_id=str(i))
            for i in range(12)]
    report = cb.validate_taker_convention(ws, rest)
    assert report["sides_disagree"] == 12
    assert report["verdict"] == "INVERSION WRONG"


def test_taker_convention_validator_refuses_to_decide_on_thin_overlap():
    ts = datetime(2026, 12, 4, 19, 50, 27, tzinfo=UTC)
    ws = [Trade(ts=ts, price_usd=48_000.0, size_btc=1.0, side="buy", trade_id="1")]
    rest = [Trade(ts=ts, price_usd=48_000.0, size_btc=1.0, side="buy", trade_id="1")]
    assert cb.validate_taker_convention(ws, rest)["verdict"] == "insufficient overlap to decide"
    assert cb.validate_taker_convention([], [])["inversion_correct"] is None


# ---- Kraken --------------------------------------------------------------

#: Captured live from GET /0/public/Trades?pair=XBTUSD&count=3
KRAKEN_ROWS = [
    ["48704.50000", "0.05606000", 1796413872.7605507, "s", "l", "", 119786465],
    ["48699.50000", "0.01026705", 1796413872.7605507, "b", "l", "", 119786466],
]


def test_kraken_rows_parse_with_taker_sides():
    trades = kraken.parse_trade_rows(KRAKEN_ROWS)
    assert len(trades) == 2
    assert trades[0].side == "sell"
    assert trades[1].side == "buy"
    assert trades[0].price_usd == pytest.approx(48_704.5)
    assert trades[0].trade_id == "119786465"
    assert trades[0].ts.tzinfo == UTC


def test_kraken_skips_malformed_rows():
    rows = [["bad", "x", "y", "b"], KRAKEN_ROWS[0], []]
    assert len(kraken.parse_trade_rows(rows)) == 1


def test_kraken_reader_keeps_cursor_as_string_for_precision():
    """
    The cursor is nanoseconds since epoch. Coercing it to float would lose
    precision and silently skip or re-read trades.
    """
    reader = kraken.KrakenTapeReader()
    assert reader.cursor is None
    reader.cursor = "1796413872760550780"
    assert isinstance(reader.cursor, str)
    assert float(reader.cursor) != int(reader.cursor)  # float() really does lose it


# ---- Coinalyze -----------------------------------------------------------

def test_coinalyze_without_key_reports_insufficient_not_silence(monkeypatch):
    """
    A missing liquidation feed must appear in the data as an explicit gap,
    because several planned signals depend on liquidations existing.
    """
    monkeypatch.delenv("COINALYZE_API_KEY", raising=False)
    import asyncio

    obs = asyncio.run(coinalyze.fetch_liquidations(client=None))
    assert {o.metric for o in obs} == {"liquidations_long", "liquidations_short"}
    for o in obs:
        assert o.value is None
        assert o.quality is Quality.INSUFFICIENT
        assert "COINALYZE_API_KEY" in o.quality_note
        assert o.source is Source.COINALYZE
        assert not o.usable_for_signals


def test_coinalyze_open_interest_without_key_is_insufficient(monkeypatch):
    monkeypatch.delenv("COINALYZE_API_KEY", raising=False)
    import asyncio

    obs = asyncio.run(coinalyze.fetch_open_interest(client=None))
    assert len(obs) == 1
    assert obs[0].metric == "open_interest_aggregate"
    assert obs[0].unit is Unit.USD       # never BTC: it is a USD aggregate
    assert obs[0].value is None


def test_coinalyze_access_check_reports_unconfigured(monkeypatch):
    monkeypatch.delenv("COINALYZE_API_KEY", raising=False)
    import asyncio

    assert asyncio.run(coinalyze.check_access(client=None)) == {
        "configured": False,
        "reason": "COINALYZE_API_KEY not set",
    }
