"""Tests for unit safety and observation provenance."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from btcintel.records import (
    ContractType,
    Observation,
    Quality,
    Source,
    insufficient,
)
from btcintel.units import (
    HOURS_PER_YEAR,
    Unit,
    UnitError,
    annualize_funding,
    assert_additive,
    btc_from_notional,
    funding_to_period,
)

UTC = timezone.utc
T0 = datetime(2026, 12, 4, 19, 50, 0, tzinfo=UTC)


# ---- units ---------------------------------------------------------------

def test_refuses_to_add_btc_to_usd():
    with pytest.raises(UnitError, match="refusing to combine"):
        assert_additive(Unit.BTC, Unit.USD)


def test_refuses_to_add_contracts_to_btc():
    """Contract counts are not coin counts. This is the trap this guards."""
    with pytest.raises(UnitError):
        assert_additive(Unit.CONTRACTS, Unit.BTC)


def test_refuses_to_add_non_additive_units():
    with pytest.raises(UnitError, match="not an additive quantity"):
        assert_additive(Unit.RATIO, Unit.RATIO)


def test_allows_matching_additive_units():
    assert assert_additive(Unit.BTC, Unit.BTC) is Unit.BTC


def test_hyperliquid_hourly_funding_annualizes():
    """Verified live value: Hyperliquid BTC funding 0.0000125 per hour."""
    assert annualize_funding(0.0000125, Unit.RATE_PER_HOUR) == pytest.approx(
        0.0000125 * HOURS_PER_YEAR
    )
    assert annualize_funding(0.0000125, Unit.RATE_PER_HOUR) * 100 == pytest.approx(
        10.95, abs=0.01
    )


def test_hourly_and_8h_funding_are_not_comparable_raw():
    """
    The same raw number means very different things on each convention.
    Hyperliquid funds hourly, Binance and Bybit every 8 hours, so comparing
    the unscaled figures is an eight-fold error.
    """
    hourly = annualize_funding(0.0001, Unit.RATE_PER_HOUR)
    eight_hourly = annualize_funding(0.0001, Unit.RATE_PER_8H)
    assert hourly == pytest.approx(eight_hourly * 8)


def test_funding_period_conversion_roundtrips():
    original = 0.0000125
    as_8h = funding_to_period(original, Unit.RATE_PER_HOUR, Unit.RATE_PER_8H)
    back = funding_to_period(as_8h, Unit.RATE_PER_8H, Unit.RATE_PER_HOUR)
    assert as_8h == pytest.approx(original * 8)
    assert back == pytest.approx(original)


def test_funding_conversion_rejects_non_funding_unit():
    with pytest.raises(UnitError, match="not a funding-rate unit"):
        annualize_funding(0.1, Unit.BTC)


def test_notional_conversion_requires_positive_price():
    assert btc_from_notional(48_000.0, 48_000.0) == pytest.approx(1.0)
    with pytest.raises(UnitError, match="price must be positive"):
        btc_from_notional(48_000.0, 0.0)


# ---- records -------------------------------------------------------------

def _ok_observation(**over) -> Observation:
    base = dict(
        metric="open_interest",
        value=49_212.746,
        unit=Unit.BTC,
        source=Source.HYPERLIQUID,
        symbol="BTC",
        contract_type=ContractType.PERPETUAL,
        observed_at=T0,
    )
    base.update(over)
    return Observation(**base)


def test_observation_rejects_naive_timestamps():
    with pytest.raises(ValidationError, match="timezone-aware"):
        _ok_observation(observed_at=datetime(2026, 12, 4, 19, 50))


def test_observation_normalizes_to_utc():
    eastern = timezone(timedelta(hours=-5))
    obs = _ok_observation(observed_at=datetime(2026, 12, 4, 14, 50, tzinfo=eastern))
    assert obs.observed_at == T0
    assert obs.observed_at.tzinfo == UTC


def test_missing_value_cannot_be_quality_ok():
    """The core honesty rule: absence is never reported as a clean reading."""
    with pytest.raises(ValidationError, match="missing value cannot be quality OK"):
        _ok_observation(value=None)


def test_degraded_quality_requires_a_note():
    with pytest.raises(ValidationError, match="requires a note"):
        _ok_observation(quality=Quality.STALE)

    obs = _ok_observation(quality=Quality.STALE, quality_note="12 minutes old")
    assert obs.quality_note == "12 minutes old"


def test_window_end_cannot_precede_start():
    with pytest.raises(ValidationError, match="precedes window_start"):
        _ok_observation(window_start=T0, window_end=T0 - timedelta(seconds=60))


def test_usable_for_signals_gating():
    assert _ok_observation().usable_for_signals
    assert _ok_observation(
        quality=Quality.PARTIAL, quality_note="single venue"
    ).usable_for_signals
    assert not _ok_observation(
        quality=Quality.STALE, quality_note="old"
    ).usable_for_signals
    assert not insufficient(
        metric="liquidations",
        unit=Unit.USD,
        source=Source.COINALYZE,
        symbol="BTCUSDT_PERP.A",
        contract_type=ContractType.AGGREGATE,
        note="no API key configured",
    ).usable_for_signals


def test_insufficient_helper_records_the_gap_explicitly():
    obs = insufficient(
        metric="liquidations_long",
        unit=Unit.USD,
        source=Source.COINALYZE,
        symbol="BTCUSDT_PERP.A",
        contract_type=ContractType.AGGREGATE,
        note="COINALYZE_API_KEY not set",
        endpoint="/v1/liquidation-history",
    )
    assert obs.value is None
    assert obs.quality is Quality.INSUFFICIENT
    assert obs.meta["endpoint"] == "/v1/liquidation-history"


def test_age_seconds():
    obs = _ok_observation(observed_at=T0)
    assert obs.age_seconds(now=T0 + timedelta(seconds=90)) == pytest.approx(90.0)
