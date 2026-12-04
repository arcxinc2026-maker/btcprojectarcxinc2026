"""
The observation record.

Every number this system stores is an Observation carrying its own
provenance: which venue, which instrument, what unit, when the market
produced it, when we ingested it, and how much we trust it.

The Quality field is the mechanism that keeps the system honest. A partial
sample is recorded as PARTIAL or INSUFFICIENT, never silently promoted to a
market-wide fact.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

from .units import Unit


class ContractType(str, Enum):
    SPOT = "SPOT"
    PERPETUAL = "PERPETUAL"
    AGGREGATE = "AGGREGATE"      # cross-venue aggregate (e.g. Coinalyze)
    DERIVED = "DERIVED"          # computed by us from other observations


class Quality(str, Enum):
    OK = "OK"
    #: Real data, but not the complete population it would ideally describe
    #: (e.g. CVD from one venue rather than the whole market).
    PARTIAL = "PARTIAL"
    #: The underlying feed was interrupted or the sample is too sparse to
    #: support the metric. Must not be used for signal generation.
    INSUFFICIENT = "INSUFFICIENT"
    #: Data is real but older than its freshness budget.
    STALE = "STALE"


class Source(str, Enum):
    COINBASE = "coinbase"
    KRAKEN = "kraken"
    HYPERLIQUID = "hyperliquid"
    COINALYZE = "coinalyze"
    DERIVED = "derived"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Observation(BaseModel):
    """One measurement, fully self-describing."""

    metric: str
    value: float | None
    unit: Unit
    source: Source
    symbol: str
    contract_type: ContractType

    #: When the market produced this (exchange event time where available).
    observed_at: datetime
    #: When we recorded it.
    ingested_at: datetime = Field(default_factory=utcnow)

    #: For interval metrics (CVD over a bucket, candle volume).
    window_start: datetime | None = None
    window_end: datetime | None = None

    quality: Quality = Quality.OK
    quality_note: str | None = None

    #: Free-form provenance: endpoint, trade count, sample coverage.
    meta: dict = Field(default_factory=dict)

    @field_validator("observed_at", "ingested_at", "window_start", "window_end")
    @classmethod
    def _must_be_utc(cls, v: datetime | None) -> datetime | None:
        """All timestamps are stored UTC-aware. Naive datetimes are rejected."""
        if v is None:
            return None
        if v.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware (UTC)")
        return v.astimezone(timezone.utc)

    @model_validator(mode="after")
    def _check_consistency(self) -> "Observation":
        if self.window_start and self.window_end:
            if self.window_end < self.window_start:
                raise ValueError("window_end precedes window_start")
        if self.value is None and self.quality is Quality.OK:
            raise ValueError("a missing value cannot be quality OK")
        if self.quality is not Quality.OK and not self.quality_note:
            raise ValueError(f"quality {self.quality.value} requires a note")
        return self

    @property
    def usable_for_signals(self) -> bool:
        """Only OK and PARTIAL data may feed signal modules."""
        return (
            self.value is not None
            and self.quality in (Quality.OK, Quality.PARTIAL)
        )

    def age_seconds(self, now: datetime | None = None) -> float:
        return ((now or utcnow()) - self.observed_at).total_seconds()


def insufficient(
    metric: str,
    unit: Unit,
    source: Source,
    symbol: str,
    contract_type: ContractType,
    note: str,
    observed_at: datetime | None = None,
    **meta,
) -> Observation:
    """
    Build an explicit 'we could not measure this' record.

    Recording the absence is the point: a gap in the data is itself an
    observation, and downstream code must see it rather than infer silence.
    """
    return Observation(
        metric=metric,
        value=None,
        unit=unit,
        source=source,
        symbol=symbol,
        contract_type=contract_type,
        observed_at=observed_at or utcnow(),
        quality=Quality.INSUFFICIENT,
        quality_note=note,
        meta=meta,
    )
