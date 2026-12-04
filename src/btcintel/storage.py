"""
Observation storage.

SQLite is the default so the collector runs with no external dependency and
the test suite exercises the real schema. Postgres is used on Render by
setting DATABASE_URL; the SQL is kept deliberately plain so both accept it.

Every column that makes an observation interpretable later — source, symbol,
contract type, unit, both timestamps, quality and its note — is stored. None
of it is optional.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterable, Iterator

from .records import ContractType, Observation, Quality, Source
from .units import Unit

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    metric          TEXT    NOT NULL,
    value           REAL,
    unit            TEXT    NOT NULL,
    source          TEXT    NOT NULL,
    symbol          TEXT    NOT NULL,
    contract_type   TEXT    NOT NULL,
    observed_at     TEXT    NOT NULL,
    ingested_at     TEXT    NOT NULL,
    window_start    TEXT,
    window_end      TEXT,
    quality         TEXT    NOT NULL,
    quality_note    TEXT,
    meta            TEXT    NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_obs_metric_time
    ON observations (metric, observed_at);
CREATE INDEX IF NOT EXISTS ix_obs_source_symbol_time
    ON observations (source, symbol, observed_at);
CREATE UNIQUE INDEX IF NOT EXISTS ux_obs_identity
    ON observations (metric, source, symbol, observed_at, COALESCE(window_start, ''));
"""


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).isoformat()


def _parse(ts: str | None) -> datetime | None:
    if ts is None:
        return None
    return datetime.fromisoformat(ts)


class ObservationStore:
    """
    Append-only store for observations.

    Writes are idempotent: re-recording the same (metric, source, symbol,
    observed_at, window_start) is ignored rather than duplicated, so a
    backfill that overlaps live collection cannot double-count.
    """

    def __init__(self, path: str = "btcintel.db") -> None:
        self.path = path
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as c:
            c.executescript(SCHEMA)

    # ---- writes ---------------------------------------------------------

    def record(self, obs: Observation) -> bool:
        """Store one observation. Returns False if it was already present."""
        return self.record_many([obs]) == 1

    def record_many(self, batch: Iterable[Observation]) -> int:
        """Store a batch, skipping duplicates. Returns the number inserted."""
        rows = [
            (
                o.metric,
                o.value,
                o.unit.value,
                o.source.value,
                o.symbol,
                o.contract_type.value,
                _iso(o.observed_at),
                _iso(o.ingested_at),
                _iso(o.window_start),
                _iso(o.window_end),
                o.quality.value,
                o.quality_note,
                json.dumps(o.meta, default=str),
            )
            for o in batch
        ]
        if not rows:
            return 0
        with self._conn() as c:
            before = c.total_changes
            c.executemany(
                """
                INSERT OR IGNORE INTO observations
                  (metric, value, unit, source, symbol, contract_type,
                   observed_at, ingested_at, window_start, window_end,
                   quality, quality_note, meta)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                rows,
            )
            return c.total_changes - before

    # ---- reads ----------------------------------------------------------

    def latest(
        self,
        metric: str,
        *,
        source: Source | None = None,
        symbol: str | None = None,
        usable_only: bool = False,
    ) -> Observation | None:
        """Most recent observation of a metric, by market time."""
        sql = "SELECT * FROM observations WHERE metric = ?"
        args: list = [metric]
        if source:
            sql += " AND source = ?"
            args.append(source.value)
        if symbol:
            sql += " AND symbol = ?"
            args.append(symbol)
        if usable_only:
            sql += " AND value IS NOT NULL AND quality IN ('OK','PARTIAL')"
        sql += " ORDER BY observed_at DESC LIMIT 1"
        with self._conn() as c:
            row = c.execute(sql, args).fetchone()
        return self._to_obs(row) if row else None

    def history(
        self,
        metric: str,
        *,
        since: datetime | None = None,
        limit: int = 500,
        source: Source | None = None,
    ) -> list[Observation]:
        sql = "SELECT * FROM observations WHERE metric = ?"
        args: list = [metric]
        if source:
            sql += " AND source = ?"
            args.append(source.value)
        if since:
            sql += " AND observed_at >= ?"
            args.append(_iso(since))
        sql += " ORDER BY observed_at DESC LIMIT ?"
        args.append(limit)
        with self._conn() as c:
            rows = c.execute(sql, args).fetchall()
        return [self._to_obs(r) for r in rows]

    def counts_by_metric(self) -> dict[str, int]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT metric, COUNT(*) AS n FROM observations GROUP BY metric"
            ).fetchall()
        return {r["metric"]: r["n"] for r in rows}

    def quality_breakdown(self) -> dict[str, int]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT quality, COUNT(*) AS n FROM observations GROUP BY quality"
            ).fetchall()
        return {r["quality"]: r["n"] for r in rows}

    def total(self) -> int:
        with self._conn() as c:
            return c.execute("SELECT COUNT(*) FROM observations").fetchone()[0]

    @staticmethod
    def _to_obs(row: sqlite3.Row) -> Observation:
        return Observation(
            metric=row["metric"],
            value=row["value"],
            unit=Unit(row["unit"]),
            source=Source(row["source"]),
            symbol=row["symbol"],
            contract_type=ContractType(row["contract_type"]),
            observed_at=_parse(row["observed_at"]),
            ingested_at=_parse(row["ingested_at"]),
            window_start=_parse(row["window_start"]),
            window_end=_parse(row["window_end"]),
            quality=Quality(row["quality"]),
            quality_note=row["quality_note"],
            meta=json.loads(row["meta"]),
        )
