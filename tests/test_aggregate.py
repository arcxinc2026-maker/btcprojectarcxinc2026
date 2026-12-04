"""Tests for tape aggregation, with emphasis on sample-completeness rules."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from btcintel.aggregate import (
    MIN_COVERAGE,
    Trade,
    TapeAggregator,
    floor_to_bucket,
    relative_volume,
)
from btcintel.records import ContractType, Quality, Source

UTC = timezone.utc
T0 = datetime(2026, 12, 4, 19, 50, 0, tzinfo=UTC)


def agg(bucket_seconds: int = 60) -> TapeAggregator:
    return TapeAggregator(
        source=Source.COINBASE,
        symbol="BTC-USD",
        contract_type=ContractType.SPOT,
        bucket_seconds=bucket_seconds,
        metric_prefix="spot_cvd",
    )


def test_floor_to_bucket_aligns_to_utc():
    ts = datetime(2026, 12, 4, 19, 50, 37, 500_000, tzinfo=UTC)
    assert floor_to_bucket(ts, 60) == datetime(2026, 12, 4, 19, 50, 0, tzinfo=UTC)
    assert floor_to_bucket(ts, 300) == datetime(2026, 12, 4, 19, 50, 0, tzinfo=UTC)
    assert floor_to_bucket(ts, 900) == datetime(2026, 12, 4, 19, 45, 0, tzinfo=UTC)
    assert floor_to_bucket(ts, 3600) == datetime(2026, 12, 4, 19, 0, 0, tzinfo=UTC)


def test_trade_rejects_naive_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        Trade(ts=datetime(2026, 12, 4, 19, 50), price_usd=48000.0, size_btc=1.0, side="buy")


def test_trade_rejects_unknown_side():
    with pytest.raises(ValueError, match="side must be"):
        Trade(ts=T0, price_usd=48000.0, size_btc=1.0, side="B")


def test_signed_size_and_notional():
    buy = Trade(ts=T0, price_usd=50_000.0, size_btc=2.0, side="buy")
    sell = Trade(ts=T0, price_usd=50_000.0, size_btc=0.5, side="sell")
    assert buy.signed_size == 2.0
    assert sell.signed_size == -0.5
    assert buy.notional_usd == 100_000.0


def test_full_coverage_bucket_is_partial_not_ok():
    """
    Single-venue tape is real data but is not the whole market, so the best
    quality it can earn is PARTIAL. Nothing here is ever market-wide OK.
    """
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=5), price_usd=48_000.0, size_btc=3.0, side="buy"))
    a.add(Trade(ts=T0 + timedelta(seconds=30), price_usd=48_010.0, size_btc=1.0, side="sell"))

    obs = a.drain(now=T0 + timedelta(seconds=61))
    by_metric = {o.metric: o for o in obs}

    delta = by_metric["spot_cvd_delta"]
    assert delta.quality is Quality.PARTIAL
    assert delta.value == pytest.approx(2.0)
    assert delta.unit.value == "BTC"
    assert delta.window_start == T0
    assert delta.window_end == T0 + timedelta(seconds=60)
    assert delta.meta["trades"] == 2
    assert delta.usable_for_signals


def test_gap_makes_bucket_insufficient_and_value_none():
    """A feed gap must void the bucket, not produce a scaled-up guess."""
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=1), price_usd=48_000.0, size_btc=5.0, side="buy"))
    # Feed drops after 2s and never returns within the bucket.
    a.mark_disconnected(T0 + timedelta(seconds=2))

    obs = a.drain(now=T0 + timedelta(seconds=61))
    delta = next(o for o in obs if o.metric == "spot_cvd_delta")

    assert delta.quality is Quality.INSUFFICIENT
    assert delta.value is None
    assert "covered" in (delta.quality_note or "")
    assert not delta.usable_for_signals


def test_insufficient_bucket_does_not_move_cumulative_cvd():
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=1), price_usd=48_000.0, size_btc=9.0, side="buy"))
    a.mark_disconnected(T0 + timedelta(seconds=2))
    a.drain(now=T0 + timedelta(seconds=61))

    assert a.cumulative_btc == 0.0

    # A clean bucket afterwards does advance it.
    t1 = T0 + timedelta(seconds=60)
    a.mark_connected(t1)
    a.add(Trade(ts=t1 + timedelta(seconds=10), price_usd=48_000.0, size_btc=4.0, side="buy"))
    a.add(Trade(ts=t1 + timedelta(seconds=20), price_usd=48_000.0, size_btc=1.5, side="sell"))
    a.drain(now=t1 + timedelta(seconds=61))

    assert a.cumulative_btc == pytest.approx(2.5)


def test_connected_bucket_with_no_trades_is_insufficient():
    a = agg()
    a.mark_connected(T0)
    obs = a.drain(now=T0 + timedelta(seconds=61))
    delta = next(o for o in obs if o.metric == "spot_cvd_delta")
    assert delta.quality is Quality.INSUFFICIENT
    assert "no trades" in (delta.quality_note or "")


def test_coverage_threshold_boundary():
    """Just under the threshold voids the bucket; at or above it survives."""
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=1), price_usd=48_000.0, size_btc=1.0, side="buy"))
    # Cover 97% of 60s = 58.2s, below MIN_COVERAGE of 98%.
    a.mark_disconnected(T0 + timedelta(seconds=58.2))
    delta = next(
        o for o in a.drain(now=T0 + timedelta(seconds=61))
        if o.metric == "spot_cvd_delta"
    )
    assert MIN_COVERAGE == 0.98
    assert delta.quality is Quality.INSUFFICIENT


def test_vwap_and_taker_ratio():
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=1), price_usd=40_000.0, size_btc=1.0, side="buy"))
    a.add(Trade(ts=T0 + timedelta(seconds=2), price_usd=60_000.0, size_btc=1.0, side="sell"))

    by_metric = {o.metric: o for o in a.drain(now=T0 + timedelta(seconds=61))}
    assert by_metric["vwap"].value == pytest.approx(50_000.0)
    assert by_metric["taker_buy_ratio"].value == pytest.approx(0.5)
    assert by_metric["volume"].value == pytest.approx(2.0)


def test_trades_are_routed_to_their_own_bucket():
    """Late-arriving trades land in the bucket their timestamp belongs to."""
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=10), price_usd=48_000.0, size_btc=1.0, side="buy"))
    a.add(Trade(ts=T0 + timedelta(seconds=70), price_usd=48_000.0, size_btc=2.0, side="buy"))

    obs = a.drain(now=T0 + timedelta(seconds=121))
    deltas = [o for o in obs if o.metric == "spot_cvd_delta"]
    assert len(deltas) == 2
    assert deltas[0].value == pytest.approx(1.0)
    assert deltas[1].value == pytest.approx(2.0)


def test_drain_only_emits_elapsed_buckets():
    a = agg()
    a.mark_connected(T0)
    a.add(Trade(ts=T0 + timedelta(seconds=5), price_usd=48_000.0, size_btc=1.0, side="buy"))
    assert a.drain(now=T0 + timedelta(seconds=30)) == []
    assert a.drain(now=T0 + timedelta(seconds=61)) != []


def test_relative_volume_requires_history():
    assert relative_volume(100.0, []) is None
    assert relative_volume(100.0, [50.0] * 19) is None

    obs = relative_volume(100.0, [50.0] * 25)
    assert obs is not None
    assert obs.value == pytest.approx(2.0)
    assert obs.quality is Quality.PARTIAL
    assert obs.meta["sample_size"] == 25
