"""
The synchronized market snapshot.

Everything here is assembled from stored observations, and every field keeps
its unit, source, market timestamp, age and quality. A field that cannot be
measured appears as null with a stated reason; it is never omitted and never
filled with a guess.

`synchronized` is the field to read first. Legs collected seconds apart are
not a synchronized observation of the market, and the snapshot says so rather
than implying a single instant.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .records import Observation, Quality, Source
from .storage import ObservationStore
from .units import Unit, annualize_funding

#: Maximum spread between the oldest and newest leg for the snapshot to be
#: called synchronized.
SYNC_TOLERANCE_SECONDS = 10.0

#: (field name, metric, preferred source)
FIELDS: list[tuple[str, str, Source | None]] = [
    ("spot_mid_price", "spot_mid_price", Source.COINBASE),
    ("spot_bid", "spot_bid", Source.COINBASE),
    ("spot_ask", "spot_ask", Source.COINBASE),
    ("kraken_spot_usd", "spot_last_usd", Source.KRAKEN),
    ("kraken_spot_usdt", "spot_last_usdt", Source.KRAKEN),
    ("perp_mark_price", "mark_price", Source.HYPERLIQUID),
    ("perp_oracle_price", "oracle_price", Source.HYPERLIQUID),
    ("open_interest_btc", "open_interest", Source.HYPERLIQUID),
    ("open_interest_aggregate_usd", "open_interest_aggregate", Source.COINALYZE),
    ("funding_rate_hourly", "funding_rate", Source.HYPERLIQUID),
    ("premium", "premium", Source.HYPERLIQUID),
    ("volume_24h_btc", "volume_24h", Source.HYPERLIQUID),
    ("spot_cvd_1m", "spot_cvd_delta", Source.COINBASE),
    ("spot_cvd_cumulative", "spot_cvd_cumulative", Source.COINBASE),
    ("futures_cvd_1m", "fut_cvd_delta", Source.HYPERLIQUID),
    ("futures_cvd_cumulative", "fut_cvd_cumulative", Source.HYPERLIQUID),
    ("kraken_spot_cvd_1m", "kraken_spot_cvd_delta", Source.KRAKEN),
    ("liquidations_long_usd", "liquidations_long", Source.COINALYZE),
    ("liquidations_short_usd", "liquidations_short", Source.COINALYZE),
]


def _render(obs: Observation | None, now: datetime, metric: str) -> dict:
    if obs is None:
        return {
            "value": None,
            "quality": "INSUFFICIENT",
            "reason": f"no observation of {metric} has been recorded yet",
        }
    age = obs.age_seconds(now)
    return {
        "value": obs.value,
        "unit": obs.unit.value,
        "source": obs.source.value,
        "symbol": obs.symbol,
        "contract_type": obs.contract_type.value,
        "observed_at": obs.observed_at.isoformat(),
        "age_seconds": round(age, 2),
        "quality": obs.quality.value,
        "reason": obs.quality_note,
        "window": (
            {
                "start": obs.window_start.isoformat(),
                "end": obs.window_end.isoformat(),
            }
            if obs.window_start and obs.window_end
            else None
        ),
        "meta": obs.meta or None,
    }


def build_snapshot(store: ObservationStore, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)

    fields: dict[str, dict] = {}
    observations: dict[str, Observation] = {}
    for name, metric, source in FIELDS:
        obs = store.latest(metric, source=source)
        if obs is not None:
            observations[name] = obs
        fields[name] = _render(obs, now, metric)

    # Funding comparability: the raw hourly number is not comparable to the
    # 8-hourly convention most published thresholds assume.
    funding = observations.get("funding_rate_hourly")
    if funding is not None and funding.value is not None:
        annual = annualize_funding(funding.value, Unit.RATE_PER_HOUR)
        fields["funding_annualized_pct"] = {
            "value": round(annual * 100, 4),
            "unit": "PERCENT_ANNUALIZED",
            "source": funding.source.value,
            "observed_at": funding.observed_at.isoformat(),
            "quality": funding.quality.value,
            "reason": "derived from an HOURLY venue rate; "
                      "not comparable to 8h figures unscaled",
        }

    # Spot/perp basis, only when both legs are usable.
    spot = observations.get("spot_mid_price")
    perp = observations.get("perp_mark_price")
    if spot and perp and spot.usable_for_signals and perp.usable_for_signals:
        fields["perp_spot_basis_usd"] = {
            "value": round(perp.value - spot.value, 2),
            "unit": "USD",
            "source": "derived",
            "quality": "PARTIAL",
            "reason": f"{perp.source.value} perp mark minus {spot.source.value} spot mid",
            "leg_age_gap_seconds": round(
                abs(perp.age_seconds(now) - spot.age_seconds(now)), 2
            ),
        }
    else:
        fields["perp_spot_basis_usd"] = {
            "value": None,
            "quality": "INSUFFICIENT",
            "reason": "requires usable spot and perp prices",
        }

    ages = [o.age_seconds(now) for o in observations.values() if o.value is not None]
    spread = (max(ages) - min(ages)) if ages else None

    usable = sum(1 for o in observations.values() if o.usable_for_signals)
    measured = sum(1 for o in observations.values() if o.value is not None)

    return {
        "as_of_utc": now.isoformat(timespec="milliseconds"),
        "synchronized": bool(spread is not None and spread <= SYNC_TOLERANCE_SECONDS),
        "sync_spread_seconds": round(spread, 2) if spread is not None else None,
        "sync_tolerance_seconds": SYNC_TOLERANCE_SECONDS,
        "coverage": {
            "fields_requested": len(FIELDS),
            "fields_measured": measured,
            "fields_usable_for_signals": usable,
            "fields_missing": len(FIELDS) - measured,
        },
        "fields": fields,
        "disclaimer": (
            "Observations only. No directional assessment, probability or "
            "trade recommendation is expressed or implied here."
        ),
    }


def render_text(snapshot: dict) -> str:
    """Human-readable form of the snapshot, for logs and notification bodies."""
    lines: list[str] = []
    sync = "synchronized" if snapshot["synchronized"] else "NOT synchronized"
    spread = snapshot["sync_spread_seconds"]
    lines.append(f"BTC market snapshot — {snapshot['as_of_utc']} ({sync}"
                 + (f", legs span {spread}s)" if spread is not None else ")"))
    cov = snapshot["coverage"]
    lines.append(
        f"Coverage: {cov['fields_measured']}/{cov['fields_requested']} measured, "
        f"{cov['fields_usable_for_signals']} usable for signals"
    )
    lines.append("")
    for name, f in snapshot["fields"].items():
        if f.get("value") is None:
            lines.append(f"  {name}: unavailable — {f.get('reason')}")
            continue
        unit = f.get("unit", "")
        age = f.get("age_seconds")
        qual = f.get("quality", "")
        suffix = f"  [{qual}" + (f", {age}s old]" if age is not None else "]")
        lines.append(f"  {name}: {f['value']} {unit}{suffix}")
    lines.append("")
    lines.append(snapshot["disclaimer"])
    return "\n".join(lines)
