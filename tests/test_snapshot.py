"""Tests for snapshot assembly, coverage accounting and honest gaps."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from btcintel.records import ContractType, Observation, Quality, Source, insufficient
from btcintel.snapshot import SYNC_TOLERANCE_SECONDS, build_snapshot, render_text
from btcintel.storage import ObservationStore
from btcintel.units import Unit

UTC = timezone.utc
T0 = datetime(2026, 12, 4, 19, 52, 0, tzinfo=UTC)


@pytest.fixture()
def store(tmp_path) -> ObservationStore:
    return ObservationStore(path=str(tmp_path / "snap.db"))


def put(store, metric, value, unit, source, symbol, ctype, at, **kw):
    store.record(
        Observation(
            metric=metric, value=value, unit=unit, source=source, symbol=symbol,
            contract_type=ctype, observed_at=at, **kw,
        )
    )


def seed_live_values(store, at=T0):
    """The values actually captured from the live APIs on 2026-12-04."""
    put(store, "spot_mid_price", 48_936.725, Unit.PRICE_USD, Source.COINBASE,
        "BTC-USD", ContractType.SPOT, at)
    put(store, "mark_price", 49_059.0, Unit.PRICE_USD, Source.HYPERLIQUID,
        "BTC-PERP", ContractType.PERPETUAL, at)
    put(store, "open_interest", 49_212.746, Unit.BTC, Source.HYPERLIQUID,
        "BTC-PERP", ContractType.PERPETUAL, at)
    put(store, "funding_rate", 0.0000125, Unit.RATE_PER_HOUR, Source.HYPERLIQUID,
        "BTC-PERP", ContractType.PERPETUAL, at)


def test_empty_store_reports_every_field_as_insufficient(store):
    snap = build_snapshot(store, now=T0)
    assert snap["coverage"]["fields_measured"] == 0
    assert snap["coverage"]["fields_missing"] == snap["coverage"]["fields_requested"]
    assert snap["synchronized"] is False
    for name, field in snap["fields"].items():
        assert field["value"] is None
        assert field["quality"] == "INSUFFICIENT"
        assert field["reason"]


def test_fields_carry_full_provenance(store):
    seed_live_values(store)
    f = build_snapshot(store, now=T0)["fields"]["open_interest_btc"]
    assert f["value"] == pytest.approx(49_212.746)
    assert f["unit"] == "BTC"
    assert f["source"] == "hyperliquid"
    assert f["contract_type"] == "PERPETUAL"
    assert f["observed_at"] == T0.isoformat()
    assert f["quality"] == "OK"


def test_funding_is_annualized_with_an_explicit_warning(store):
    seed_live_values(store)
    f = build_snapshot(store, now=T0)["fields"]["funding_annualized_pct"]
    assert f["value"] == pytest.approx(10.95, abs=0.01)
    assert "HOURLY" in f["reason"]


def test_basis_computed_only_when_both_legs_usable(store):
    seed_live_values(store)
    f = build_snapshot(store, now=T0)["fields"]["perp_spot_basis_usd"]
    assert f["value"] == pytest.approx(49_059.0 - 48_936.725, abs=0.01)


def test_basis_withheld_when_a_leg_is_missing(store):
    put(store, "spot_mid_price", 48_936.7, Unit.PRICE_USD, Source.COINBASE,
        "BTC-USD", ContractType.SPOT, T0)
    f = build_snapshot(store, now=T0)["fields"]["perp_spot_basis_usd"]
    assert f["value"] is None
    assert f["quality"] == "INSUFFICIENT"


def test_basis_withheld_when_a_leg_is_only_insufficient(store):
    put(store, "spot_mid_price", 48_936.7, Unit.PRICE_USD, Source.COINBASE,
        "BTC-USD", ContractType.SPOT, T0)
    store.record(
        insufficient(
            metric="mark_price", unit=Unit.PRICE_USD, source=Source.HYPERLIQUID,
            symbol="BTC-PERP", contract_type=ContractType.PERPETUAL,
            note="metaAndAssetCtxs failed", observed_at=T0,
        )
    )
    assert build_snapshot(store, now=T0)["fields"]["perp_spot_basis_usd"]["value"] is None


def test_legs_collected_far_apart_are_not_called_synchronized(store):
    """
    The failure mode this guards: four legs gathered over two minutes
    presented as one instant. Price moved ~340 USD during the Phase 1 capture.
    """
    put(store, "spot_mid_price", 48_716.0, Unit.PRICE_USD, Source.COINBASE,
        "BTC-USD", ContractType.SPOT, T0 - timedelta(seconds=110))
    put(store, "mark_price", 49_059.0, Unit.PRICE_USD, Source.HYPERLIQUID,
        "BTC-PERP", ContractType.PERPETUAL, T0)

    snap = build_snapshot(store, now=T0)
    assert snap["synchronized"] is False
    assert snap["sync_spread_seconds"] == pytest.approx(110.0, abs=0.1)


def test_tight_legs_are_synchronized(store):
    seed_live_values(store, at=T0)
    put(store, "spot_last_usd", 48_704.5, Unit.PRICE_USD, Source.KRAKEN,
        "XBTUSD", ContractType.SPOT, T0 - timedelta(seconds=2))
    snap = build_snapshot(store, now=T0)
    assert snap["sync_spread_seconds"] <= SYNC_TOLERANCE_SECONDS
    assert snap["synchronized"] is True


def test_insufficient_liquidations_surface_with_their_reason(store):
    store.record(
        insufficient(
            metric="liquidations_long", unit=Unit.USD, source=Source.COINALYZE,
            symbol="BTCUSDT_PERP.A", contract_type=ContractType.AGGREGATE,
            note="COINALYZE_API_KEY not set", observed_at=T0,
        )
    )
    f = build_snapshot(store, now=T0)["fields"]["liquidations_long_usd"]
    assert f["value"] is None
    assert f["quality"] == "INSUFFICIENT"
    assert "COINALYZE_API_KEY" in f["reason"]


def test_usable_count_excludes_degraded_observations(store):
    put(store, "spot_mid_price", 48_936.7, Unit.PRICE_USD, Source.COINBASE,
        "BTC-USD", ContractType.SPOT, T0)
    put(store, "open_interest", 49_212.7, Unit.BTC, Source.HYPERLIQUID,
        "BTC-PERP", ContractType.PERPETUAL, T0,
        quality=Quality.STALE, quality_note="240s old, budget 180s")

    cov = build_snapshot(store, now=T0)["coverage"]
    assert cov["fields_measured"] == 2
    assert cov["fields_usable_for_signals"] == 1


def test_snapshot_states_it_makes_no_prediction(store):
    seed_live_values(store)
    snap = build_snapshot(store, now=T0)
    assert "No directional assessment" in snap["disclaimer"]


def test_render_text_is_readable_and_flags_gaps(store):
    seed_live_values(store)
    text = render_text(build_snapshot(store, now=T0))
    assert "BTC market snapshot" in text
    assert "open_interest_btc: 49212.746 BTC" in text
    assert "liquidations_long_usd: unavailable" in text
    assert "No directional assessment" in text
