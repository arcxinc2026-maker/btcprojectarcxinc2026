"""
The collector: long-lived WebSocket consumers plus a REST poller.

Shape of this process is dictated by a Phase 1 measurement, not preference.
The REST "recent trades" endpoints return under a second of tape, so CVD
cannot be polled; it has to be streamed. Everything else (open interest,
funding, quotes, liquidations) is polled on a 30-60s cadence.

Feed continuity is reported to the aggregators on every connect and
disconnect, so a reconnection gap shows up as an INSUFFICIENT bucket rather
than as a quietly wrong CVD.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import random
from datetime import datetime, timezone

import httpx
import websockets

from .aggregate import TapeAggregator
from .config import Settings, settings
from .records import ContractType, Observation, Quality, Source
from .sources import coinalyze, kraken
from .sources import coinbase as cb
from .sources import hyperliquid as hl
from .storage import ObservationStore

log = logging.getLogger("btcintel.collector")

#: Reconnect backoff bounds, with jitter so feeds do not resynchronize.
BACKOFF_MIN = 1.0
BACKOFF_MAX = 60.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


class FeedHealth:
    """Per-feed connection state, surfaced by /health."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.connected = False
        self.connected_since: datetime | None = None
        self.last_message_at: datetime | None = None
        self.messages = 0
        self.reconnects = 0
        self.last_error: str | None = None

    def snapshot(self) -> dict:
        return {
            "feed": self.name,
            "connected": self.connected,
            "connected_since": self.connected_since.isoformat()
            if self.connected_since
            else None,
            "last_message_at": self.last_message_at.isoformat()
            if self.last_message_at
            else None,
            "seconds_since_message": (
                round((_now() - self.last_message_at).total_seconds(), 1)
                if self.last_message_at
                else None
            ),
            "messages": self.messages,
            "reconnects": self.reconnects,
            "last_error": self.last_error,
        }


class Collector:
    def __init__(self, store: ObservationStore, cfg: Settings | None = None) -> None:
        self.store = store
        self.cfg = cfg or settings
        self.started_at = _now()
        self._tasks: list[asyncio.Task] = []
        self._stopping = asyncio.Event()

        self.spot_cvd = TapeAggregator(
            source=Source.COINBASE,
            symbol=cb.SYMBOL,
            contract_type=ContractType.SPOT,
            bucket_seconds=self.cfg.cvd_bucket_seconds,
            metric_prefix="spot_cvd",
        )
        self.fut_cvd = TapeAggregator(
            source=Source.HYPERLIQUID,
            symbol=hl.SYMBOL,
            contract_type=ContractType.PERPETUAL,
            bucket_seconds=self.cfg.cvd_bucket_seconds,
            metric_prefix="fut_cvd",
        )
        self.kraken_cvd = TapeAggregator(
            source=Source.KRAKEN,
            symbol=kraken.SYMBOL,
            contract_type=ContractType.SPOT,
            bucket_seconds=self.cfg.cvd_bucket_seconds,
            metric_prefix="kraken_spot_cvd",
        )

        self.health: dict[str, FeedHealth] = {
            "coinbase_ws": FeedHealth("coinbase_ws"),
            "hyperliquid_ws": FeedHealth("hyperliquid_ws"),
            "kraken_tape": FeedHealth("kraken_tape"),
            "rest_poller": FeedHealth("rest_poller"),
        }
        self.written = 0
        self.last_poll_error: str | None = None

    # ---- lifecycle ------------------------------------------------------

    async def start(self) -> None:
        if self.cfg.enable_coinbase_ws:
            self._spawn(self._run_ws_feed(
                name="coinbase_ws",
                url=cb.WS_URL,
                subscribe=cb.ws_subscribe_message(),
                parse=cb.parse_ws_match,
                aggregator=self.spot_cvd,
            ))
        if self.cfg.enable_hyperliquid_ws:
            self._spawn(self._run_ws_feed(
                name="hyperliquid_ws",
                url=hl.WS_URL,
                subscribe=hl.ws_subscribe_message(),
                parse=hl.parse_ws_trades,
                aggregator=self.fut_cvd,
            ))
        if self.cfg.enable_kraken_tape:
            self._spawn(self._run_kraken_tape())
        self._spawn(self._run_rest_poller())
        self._spawn(self._run_drainer())
        log.info("collector started with %d tasks", len(self._tasks))

    def _spawn(self, coro) -> None:
        self._tasks.append(asyncio.create_task(coro))

    async def stop(self) -> None:
        self._stopping.set()
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await t
        self._tasks.clear()

    # ---- websocket feeds ------------------------------------------------

    async def _run_ws_feed(
        self, *, name: str, url: str, subscribe: str, parse, aggregator: TapeAggregator
    ) -> None:
        """
        Keep one WebSocket feed alive, forever.

        Every disconnect is reported to the aggregator so the affected bucket
        is voided rather than silently under-counted.
        """
        hp = self.health[name]
        backoff = BACKOFF_MIN
        while not self._stopping.is_set():
            try:
                async with websockets.connect(
                    url, ping_interval=20, ping_timeout=20, close_timeout=5
                ) as ws:
                    await ws.send(subscribe)
                    now = _now()
                    hp.connected = True
                    hp.connected_since = now
                    hp.last_error = None
                    aggregator.mark_connected(now)
                    backoff = BACKOFF_MIN
                    log.info("%s connected", name)

                    async for raw in ws:
                        hp.messages += 1
                        hp.last_message_at = _now()
                        for trade in parse(raw if isinstance(raw, str) else raw.decode()):
                            aggregator.add(trade)
            except asyncio.CancelledError:
                aggregator.mark_disconnected(_now())
                hp.connected = False
                raise
            except Exception as e:
                hp.last_error = f"{type(e).__name__}: {e}"[:200]
                log.warning("%s dropped: %s", name, hp.last_error)
            finally:
                if hp.connected:
                    aggregator.mark_disconnected(_now())
                    hp.connected = False

            hp.reconnects += 1
            sleep_for = min(backoff, BACKOFF_MAX) * (0.5 + random.random())
            await asyncio.sleep(sleep_for)
            backoff = min(backoff * 2, BACKOFF_MAX)

    # ---- kraken cursored tape ------------------------------------------

    async def _run_kraken_tape(self) -> None:
        """
        Walk Kraken's trade tape with its `last` cursor.

        This is the one venue where REST yields a continuous read, so it acts
        as an independent check on the WebSocket-derived CVD.
        """
        hp = self.health["kraken_tape"]
        reader = kraken.KrakenTapeReader()
        async with httpx.AsyncClient() as client:
            while not self._stopping.is_set():
                try:
                    trades, report = await reader.poll(client)
                    now = _now()
                    hp.last_message_at = now
                    hp.messages += len(trades)
                    hp.connected = True
                    hp.last_error = None
                    # Coverage only counts once a cursor is established.
                    if report["continuous"]:
                        self.kraken_cvd.mark_connected(now)
                    for t in trades:
                        self.kraken_cvd.add(t)
                except asyncio.CancelledError:
                    self.kraken_cvd.mark_disconnected(_now())
                    hp.connected = False
                    raise
                except Exception as e:
                    hp.last_error = f"{type(e).__name__}: {e}"[:200]
                    hp.connected = False
                    self.kraken_cvd.mark_disconnected(_now())
                    hp.reconnects += 1
                    log.warning("kraken tape error: %s", hp.last_error)
                await asyncio.sleep(self.cfg.kraken_poll_seconds)

    # ---- rest poller ----------------------------------------------------

    async def _run_rest_poller(self) -> None:
        hp = self.health["rest_poller"]
        async with httpx.AsyncClient(
            headers={"User-Agent": "btcintel/0.1"}, follow_redirects=True
        ) as client:
            while not self._stopping.is_set():
                batch: list[Observation] = []
                try:
                    results = await asyncio.gather(
                        hl.fetch_context(client),
                        cb.fetch_quote(client),
                        kraken.fetch_quote(client),
                        coinalyze.fetch_liquidations(client),
                        coinalyze.fetch_open_interest(client),
                        return_exceptions=True,
                    )
                    for res in results:
                        if isinstance(res, BaseException):
                            self.last_poll_error = f"{type(res).__name__}: {res}"[:200]
                            log.warning("poll leg failed: %s", self.last_poll_error)
                            continue
                        batch.extend(res)

                    batch = [self._apply_freshness(o) for o in batch]
                    self.written += self.store.record_many(batch)
                    hp.connected = True
                    hp.last_message_at = _now()
                    hp.messages += len(batch)
                    hp.last_error = None
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    hp.last_error = f"{type(e).__name__}: {e}"[:200]
                    hp.connected = False
                    log.exception("rest poll cycle failed")
                await asyncio.sleep(self.cfg.poll_seconds)

    def _apply_freshness(self, obs: Observation) -> Observation:
        """Downgrade an observation to STALE once past its freshness budget."""
        budget = self.cfg.freshness_budget.get(obs.metric)
        if budget is None or obs.value is None or obs.quality is not Quality.OK:
            return obs
        age = obs.age_seconds()
        if age <= budget:
            return obs
        return obs.model_copy(
            update={
                "quality": Quality.STALE,
                "quality_note": f"{age:.0f}s old, budget {budget}s",
            }
        )

    # ---- bucket drainer -------------------------------------------------

    async def _run_drainer(self) -> None:
        """Flush completed CVD buckets to storage shortly after each boundary."""
        while not self._stopping.is_set():
            await asyncio.sleep(5)
            try:
                now = _now()
                batch: list[Observation] = []
                for aggregator in (self.spot_cvd, self.fut_cvd, self.kraken_cvd):
                    batch.extend(aggregator.drain(now))
                if batch:
                    self.written += self.store.record_many(batch)
                    log.info("drained %d bucket observations", len(batch))
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("drain cycle failed")

    # ---- reporting ------------------------------------------------------

    def health_report(self) -> dict:
        return {
            "started_at": self.started_at.isoformat(),
            "uptime_seconds": int((_now() - self.started_at).total_seconds()),
            "observations_written": self.written,
            "observations_stored": self.store.total(),
            "quality_breakdown": self.store.quality_breakdown(),
            "feeds": [h.snapshot() for h in self.health.values()],
            "last_poll_error": self.last_poll_error,
            "cvd_cumulative": {
                "spot_coinbase_btc": round(self.spot_cvd.cumulative_btc, 5),
                "futures_hyperliquid_btc": round(self.fut_cvd.cumulative_btc, 5),
                "spot_kraken_btc": round(self.kraken_cvd.cumulative_btc, 5),
                "note": "since process start; not an all-time figure",
            },
            "config": self.cfg.redacted(),
        }
