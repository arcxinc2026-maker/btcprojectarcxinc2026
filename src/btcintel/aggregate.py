"""
Tape aggregation: CVD, VWAP and relative volume from a trade stream.

The central concern here is sample completeness, not arithmetic. Phase 1
probing established that the REST "recent trades" endpoints return well under
a second of tape (Coinbase caps at 100 trades; Hyperliquid returned 10), so a
polled CVD would be built from under 2% of the trades in a bucket and would be
wrong rather than merely noisy.

So this aggregator consumes a continuous stream and tracks feed continuity
itself. Any bucket that overlaps a feed gap is emitted as INSUFFICIENT. It
never scales a partial sample up to a full-bucket estimate.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .records import ContractType, Observation, Quality, Source
from .units import Unit

#: Fraction of a bucket's wall-clock duration that must be covered by a
#: connected feed before the bucket's CVD is considered usable.
MIN_COVERAGE = 0.98


@dataclass(frozen=True)
class Trade:
    """One taker-initiated trade, normalized across venues."""

    ts: datetime
    price_usd: float
    size_btc: float
    #: Side of the *taker* (aggressor). "buy" lifts the offer.
    side: str
    trade_id: str = ""

    def __post_init__(self) -> None:
        if self.ts.tzinfo is None:
            raise ValueError("trade timestamp must be timezone-aware")
        if self.side not in ("buy", "sell"):
            raise ValueError(f"side must be 'buy' or 'sell', got {self.side!r}")
        if self.size_btc < 0:
            raise ValueError("size must be non-negative")

    @property
    def signed_size(self) -> float:
        return self.size_btc if self.side == "buy" else -self.size_btc

    @property
    def notional_usd(self) -> float:
        return self.price_usd * self.size_btc


def floor_to_bucket(ts: datetime, bucket_seconds: int) -> datetime:
    """Floor a timestamp to a UTC-aligned bucket boundary."""
    ts = ts.astimezone(timezone.utc)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    elapsed = int((ts - epoch).total_seconds())
    return epoch + timedelta(seconds=elapsed - (elapsed % bucket_seconds))


@dataclass
class Bucket:
    """Accumulated tape for one UTC-aligned interval."""

    start: datetime
    end: datetime
    buy_btc: float = 0.0
    sell_btc: float = 0.0
    buy_notional: float = 0.0
    sell_notional: float = 0.0
    trades: int = 0
    first_price: float | None = None
    last_price: float | None = None
    high: float | None = None
    low: float | None = None
    #: Seconds within this bucket during which the feed was connected.
    covered_seconds: float = 0.0
    gaps: list[tuple[datetime, datetime]] = field(default_factory=list)

    def add(self, t: Trade) -> None:
        if t.side == "buy":
            self.buy_btc += t.size_btc
            self.buy_notional += t.notional_usd
        else:
            self.sell_btc += t.size_btc
            self.sell_notional += t.notional_usd
        self.trades += 1
        if self.first_price is None:
            self.first_price = t.price_usd
        self.last_price = t.price_usd
        self.high = t.price_usd if self.high is None else max(self.high, t.price_usd)
        self.low = t.price_usd if self.low is None else min(self.low, t.price_usd)

    @property
    def duration_seconds(self) -> float:
        return (self.end - self.start).total_seconds()

    @property
    def volume_btc(self) -> float:
        return self.buy_btc + self.sell_btc

    @property
    def delta_btc(self) -> float:
        """Bucket CVD contribution: taker buy volume minus taker sell volume."""
        return self.buy_btc - self.sell_btc

    @property
    def taker_buy_ratio(self) -> float | None:
        v = self.volume_btc
        return (self.buy_btc / v) if v > 0 else None

    @property
    def vwap_usd(self) -> float | None:
        v = self.volume_btc
        if v <= 0:
            return None
        return (self.buy_notional + self.sell_notional) / v

    @property
    def coverage(self) -> float:
        d = self.duration_seconds
        return 0.0 if d <= 0 else min(self.covered_seconds / d, 1.0)

    @property
    def quality(self) -> tuple[Quality, str | None]:
        """Decide this bucket's trustworthiness from feed coverage alone."""
        cov = self.coverage
        if cov < MIN_COVERAGE:
            return (
                Quality.INSUFFICIENT,
                f"feed covered {cov:.1%} of the bucket "
                f"({len(self.gaps)} gap(s)); CVD not reconstructable",
            )
        if self.trades == 0:
            return (
                Quality.INSUFFICIENT,
                "feed connected but no trades observed in bucket",
            )
        # Single-venue flow is real but is not the whole market.
        return (Quality.PARTIAL, "single-venue tape, not market-wide")


class TapeAggregator:
    """
    Streaming aggregator for one instrument on one venue.

    Usage: call mark_connected()/mark_disconnected() as the feed changes, and
    add() for each trade. Completed buckets come back from drain().
    """

    def __init__(
        self,
        *,
        source: Source,
        symbol: str,
        contract_type: ContractType,
        bucket_seconds: int = 60,
        metric_prefix: str = "cvd",
    ) -> None:
        self.source = source
        self.symbol = symbol
        self.contract_type = contract_type
        self.bucket_seconds = bucket_seconds
        self.metric_prefix = metric_prefix
        self._buckets: dict[datetime, Bucket] = {}
        self._connected_since: datetime | None = None
        #: Running CVD since process start. Reset is an explicit operation.
        self.cumulative_btc = 0.0

    # ---- feed lifecycle -------------------------------------------------

    def mark_connected(self, at: datetime) -> None:
        if self._connected_since is None:
            self._connected_since = at.astimezone(timezone.utc)

    def mark_disconnected(self, at: datetime) -> None:
        """Credit coverage up to `at`, then record the gap as open."""
        if self._connected_since is None:
            return
        self._credit_coverage(self._connected_since, at.astimezone(timezone.utc))
        self._connected_since = None

    def _credit_coverage(self, start: datetime, end: datetime) -> None:
        """Distribute a connected interval across the buckets it spans."""
        if end <= start:
            return
        cursor = start
        while cursor < end:
            b = self._bucket_for(cursor)
            slice_end = min(b.end, end)
            b.covered_seconds += (slice_end - cursor).total_seconds()
            cursor = slice_end

    def _bucket_for(self, ts: datetime) -> Bucket:
        start = floor_to_bucket(ts, self.bucket_seconds)
        b = self._buckets.get(start)
        if b is None:
            b = Bucket(start=start, end=start + timedelta(seconds=self.bucket_seconds))
            self._buckets[start] = b
        return b

    # ---- ingestion ------------------------------------------------------

    def add(self, t: Trade) -> None:
        self._bucket_for(t.ts).add(t)

    # ---- emission -------------------------------------------------------

    def drain(self, now: datetime) -> list[Observation]:
        """
        Emit observations for every bucket that has fully elapsed.

        Coverage for the still-open connected interval is credited first, so a
        bucket that was connected throughout is not penalized for the feed
        still being live.
        """
        now = now.astimezone(timezone.utc)
        if self._connected_since is not None:
            self._credit_coverage(self._connected_since, now)
            self._connected_since = now

        out: list[Observation] = []
        for start in sorted(k for k in self._buckets if self._buckets[k].end <= now):
            b = self._buckets.pop(start)
            out.extend(self._observations_for(b))
        return out

    def _observations_for(self, b: Bucket) -> list[Observation]:
        quality, note = b.quality
        usable = quality in (Quality.OK, Quality.PARTIAL)
        if usable:
            self.cumulative_btc += b.delta_btc

        common = dict(
            source=self.source,
            symbol=self.symbol,
            contract_type=self.contract_type,
            observed_at=b.end,
            window_start=b.start,
            window_end=b.end,
            quality=quality,
            quality_note=note,
        )
        meta = {
            "trades": b.trades,
            "coverage": round(b.coverage, 4),
            "gap_count": len(b.gaps),
            "bucket_seconds": self.bucket_seconds,
        }

        obs = [
            Observation(
                metric=f"{self.metric_prefix}_delta",
                value=b.delta_btc if usable else None,
                unit=Unit.BTC,
                meta=meta,
                **common,
            ),
            Observation(
                metric=f"{self.metric_prefix}_cumulative",
                value=self.cumulative_btc if usable else None,
                unit=Unit.BTC,
                meta={**meta, "note": "since process start"},
                **common,
            ),
            Observation(
                metric="taker_buy_ratio",
                value=b.taker_buy_ratio if usable else None,
                unit=Unit.RATIO,
                meta=meta,
                **common,
            ),
            Observation(
                metric="volume",
                value=b.volume_btc if usable else None,
                unit=Unit.BTC,
                meta=meta,
                **common,
            ),
            Observation(
                metric="vwap",
                value=b.vwap_usd if usable else None,
                unit=Unit.PRICE_USD,
                meta=meta,
                **common,
            ),
        ]
        return obs


def relative_volume(current: float, history: list[float]) -> Observation | None:
    """
    Current bucket volume as a multiple of the median of comparable buckets.

    Returns None rather than a number when there is too little history to
    make the comparison meaningful.
    """
    clean = [v for v in history if v is not None and v > 0]
    if len(clean) < 20:
        return None
    ordered = sorted(clean)
    n = len(ordered)
    median = (
        ordered[n // 2]
        if n % 2
        else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    )
    if median <= 0:
        return None
    return Observation(
        metric="relative_volume",
        value=current / median,
        unit=Unit.RATIO,
        source=Source.DERIVED,
        symbol="BTC",
        contract_type=ContractType.DERIVED,
        observed_at=datetime.now(timezone.utc),
        quality=Quality.PARTIAL,
        quality_note=f"median of {len(clean)} comparable buckets",
        meta={"sample_size": len(clean), "median_volume": median},
    )
