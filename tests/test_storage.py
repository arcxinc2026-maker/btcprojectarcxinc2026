"""Tests for the observation store, run against a real SQLite database."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from btcintel.records import ContractType, Observation, Quality, Source, insufficient
from btcintel.storage import ObservationStore
from btcintel.units import Unit

UTC = timezone.utc
T0 = datetime(2026, 12, 4, 19, 50, 0, tzinfo=UTC)


@pytest.fixture()
def store(tmp_path) -> ObservationStore:
    return ObservationStore(path=str(tmp_path / "test.db"))


def oi(value: float, at: datetime) -> Observation:
    return Observation(
        metric="open_interest",
        value=value,
        unit=Unit.BTC,
        source=Source.HYPERLIQUID,
        symbol="BTC",
        contract_type=ContractType.PERPETUAL,
        observed_at=at,
    )


def test_roundtrip_preserves_every_field(store):
    original = Observation(
        metric="spot_cvd_delta",
        value=0.72341,
        unit=Unit.BTC,
        source=Source.COINBASE,
        symbol="BTC-USD",
        contract_type=ContractType.SPOT,
        observed_at=T0,
        window_start=T0 - timedelta(seconds=60),
        window_end=T0,
        quality=Quality.PARTIAL,
        quality_note="single-venue tape, not market-wide",
        meta={"trades": 100, "coverage": 1.0},
    )
    assert store.record(original)

    got = store.latest("spot_cvd_delta")
    assert got is not None
    assert got.value == pytest.approx(0.72341)
    assert got.unit is Unit.BTC
    assert got.source is Source.COINBASE
    assert got.symbol == "BTC-USD"
    assert got.contract_type is ContractType.SPOT
    assert got.observed_at == T0
    assert got.window_start == T0 - timedelta(seconds=60)
    assert got.quality is Quality.PARTIAL
    assert got.quality_note == "single-venue tape, not market-wide"
    assert got.meta["trades"] == 100


def test_duplicate_writes_are_ignored(store):
    """
    Idempotency matters because backfill will overlap live collection, and a
    double-counted CVD bucket is a silent data corruption.
    """
    assert store.record(oi(49_212.746, T0)) is True
    assert store.record(oi(49_212.746, T0)) is False
    assert store.total() == 1


def test_same_metric_different_timestamp_is_a_new_row(store):
    store.record(oi(49_212.0, T0))
    store.record(oi(49_300.0, T0 + timedelta(minutes=1)))
    assert store.total() == 2
    assert store.latest("open_interest").value == pytest.approx(49_300.0)


def test_latest_orders_by_market_time_not_insertion_order(store):
    store.record(oi(100.0, T0 + timedelta(minutes=5)))
    store.record(oi(200.0, T0))          # inserted second, older event time
    assert store.latest("open_interest").value == pytest.approx(100.0)


def test_insufficient_records_are_stored_and_excluded_by_usable_only(store):
    store.record(
        insufficient(
            metric="liquidations_long",
            unit=Unit.USD,
            source=Source.COINALYZE,
            symbol="BTCUSDT_PERP.A",
            contract_type=ContractType.AGGREGATE,
            note="COINALYZE_API_KEY not set",
            observed_at=T0,
        )
    )
    # The gap is persisted...
    assert store.latest("liquidations_long") is not None
    assert store.latest("liquidations_long").value is None
    # ...but is invisible to anything asking for usable data.
    assert store.latest("liquidations_long", usable_only=True) is None


def test_usable_only_skips_stale_and_null(store):
    store.record(oi(49_000.0, T0))
    store.record(
        Observation(
            metric="open_interest",
            value=49_500.0,
            unit=Unit.BTC,
            source=Source.HYPERLIQUID,
            symbol="BTC",
            contract_type=ContractType.PERPETUAL,
            observed_at=T0 + timedelta(minutes=1),
            quality=Quality.STALE,
            quality_note="feed 11 minutes behind",
        )
    )
    assert store.latest("open_interest").value == pytest.approx(49_500.0)
    assert store.latest("open_interest", usable_only=True).value == pytest.approx(49_000.0)


def test_history_window_and_limit(store):
    for i in range(10):
        store.record(oi(49_000.0 + i, T0 + timedelta(minutes=i)))

    recent = store.history("open_interest", since=T0 + timedelta(minutes=5))
    assert len(recent) == 5

    capped = store.history("open_interest", limit=3)
    assert len(capped) == 3
    assert capped[0].observed_at == T0 + timedelta(minutes=9)


def test_filter_by_source(store):
    store.record(oi(49_000.0, T0))
    store.record(
        Observation(
            metric="open_interest",
            value=1234.0,
            unit=Unit.CONTRACTS,
            source=Source.COINALYZE,
            symbol="BTCUSDT_PERP.A",
            contract_type=ContractType.AGGREGATE,
            observed_at=T0,
        )
    )
    assert store.total() == 2
    hl = store.history("open_interest", source=Source.HYPERLIQUID)
    assert len(hl) == 1
    assert hl[0].unit is Unit.BTC


def test_counts_and_quality_breakdown(store):
    store.record(oi(49_000.0, T0))
    store.record(
        insufficient(
            metric="liquidations_long",
            unit=Unit.USD,
            source=Source.COINALYZE,
            symbol="X",
            contract_type=ContractType.AGGREGATE,
            note="no key",
            observed_at=T0,
        )
    )
    assert store.counts_by_metric() == {"open_interest": 1, "liquidations_long": 1}
    assert store.quality_breakdown() == {"OK": 1, "INSUFFICIENT": 1}


def test_store_survives_reopen(tmp_path):
    path = str(tmp_path / "persist.db")
    ObservationStore(path=path).record(oi(49_212.0, T0))
    assert ObservationStore(path=path).total() == 1
