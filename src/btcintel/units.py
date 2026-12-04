"""
Explicit units and the rules for combining them.

The point of this module is to make it impossible to quietly add a
BTC-denominated quantity to a USD-denominated one, or to treat a contract
count as a coin count. Every observation carries its unit; any arithmetic
across observations goes through here and raises rather than guessing.
"""
from __future__ import annotations

from enum import Enum


class Unit(str, Enum):
    """Units we actually receive from the venues we verified."""

    BTC = "BTC"                    # coin-denominated size / open interest
    USD = "USD"                    # notional value
    CONTRACTS = "CONTRACTS"        # venue-specific contract count, NOT coins
    RATIO = "RATIO"                # dimensionless, e.g. taker buy ratio
    RATE_PER_HOUR = "RATE_PER_HOUR"      # Hyperliquid funding (hourly)
    RATE_PER_8H = "RATE_PER_8H"          # Binance/Bybit convention (8-hourly)
    RATE_ANNUALIZED = "RATE_ANNUALIZED"  # normalized for comparison
    COUNT = "COUNT"                # trade counts
    PRICE_USD = "PRICE_USD"        # a price level, not a quantity


class UnitError(ValueError):
    """Raised when units cannot be combined or converted safely."""


#: Units that may be summed with each other (identical units only).
_ADDITIVE = {
    Unit.BTC,
    Unit.USD,
    Unit.CONTRACTS,
    Unit.COUNT,
}

#: Funding-rate units and their hours-per-period.
_FUNDING_PERIOD_HOURS = {
    Unit.RATE_PER_HOUR: 1.0,
    Unit.RATE_PER_8H: 8.0,
}

HOURS_PER_YEAR = 24.0 * 365.0


def assert_additive(a: Unit, b: Unit) -> Unit:
    """Return the common unit, or raise if these may not be summed."""
    if a != b:
        raise UnitError(f"refusing to combine {a.value} with {b.value}")
    if a not in _ADDITIVE:
        raise UnitError(f"{a.value} is not an additive quantity")
    return a


def annualize_funding(rate: float, unit: Unit) -> float:
    """
    Convert a per-period funding rate to an annualized rate.

    Hyperliquid funds hourly; Binance and Bybit fund every 8 hours. Comparing
    the raw numbers across venues is meaningless, so anything cross-venue is
    annualized first. This is a linear scaling, not a compounding model.
    """
    if unit is Unit.RATE_ANNUALIZED:
        return rate
    try:
        period_hours = _FUNDING_PERIOD_HOURS[unit]
    except KeyError:
        raise UnitError(f"{unit.value} is not a funding-rate unit") from None
    return rate * (HOURS_PER_YEAR / period_hours)


def funding_to_period(rate: float, from_unit: Unit, to_unit: Unit) -> float:
    """Re-express a funding rate in another period convention."""
    if from_unit == to_unit:
        return rate
    annual = annualize_funding(rate, from_unit)
    if to_unit is Unit.RATE_ANNUALIZED:
        return annual
    try:
        period_hours = _FUNDING_PERIOD_HOURS[to_unit]
    except KeyError:
        raise UnitError(f"{to_unit.value} is not a funding-rate unit") from None
    return annual * (period_hours / HOURS_PER_YEAR)


def btc_from_notional(notional_usd: float, price_usd: float) -> float:
    """
    Convert a USD notional to BTC at an explicit price.

    Callers must pass the price they want the conversion done at, so the
    conversion is recorded as a deliberate act rather than an implicit one.
    """
    if price_usd <= 0:
        raise UnitError("price must be positive to convert notional to BTC")
    return notional_usd / price_usd
