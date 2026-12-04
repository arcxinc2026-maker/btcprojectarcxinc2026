"""
HTTP surface.

Machine-readable endpoints so the analytical partner can inspect exactly the
same evidence the collector stored, with the same quality metadata.

  GET /health        collector and feed status, storage counts
  GET /snapshot      synchronized market snapshot (JSON)
  GET /snapshot.txt  the same snapshot, human-readable
  GET /observations  raw stored observations, filterable
  GET /probe         live API accessibility probe from this host
  GET /coverage      which metrics are arriving and which are not

Milestone 1 scope: there is deliberately no /bias, /signals or /forecast
endpoint. Those arrive once the data they would rest on is proven.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse, PlainTextResponse

from .collector import Collector
from .config import settings
from .probe import probe_all
from .records import Source
from .snapshot import build_snapshot, render_text
from .sources import coinalyze
from .storage import ObservationStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("btcintel.api")

store = ObservationStore(path=settings.sqlite_path)
collector = Collector(store)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await collector.start()
    log.info("collector running")
    try:
        yield
    finally:
        await collector.stop()
        log.info("collector stopped")


app = FastAPI(
    title="BTC Directional Intelligence — data layer",
    version="0.1.0-milestone1",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    report = collector.health_report()
    feeds = report["feeds"]
    # Healthy means storing data; a single dropped feed is degraded, not dead.
    any_live = any(f["connected"] for f in feeds)
    report["status"] = "ok" if any_live else "degraded"
    report["milestone"] = 1
    return JSONResponse(report)


@app.get("/snapshot")
async def snapshot():
    return JSONResponse(build_snapshot(store))


@app.get("/snapshot.txt", response_class=PlainTextResponse)
async def snapshot_text():
    return render_text(build_snapshot(store))


@app.get("/observations")
async def observations(
    metric: str = Query(..., description="metric name, e.g. open_interest"),
    source: str | None = Query(None, description="coinbase|kraken|hyperliquid|coinalyze"),
    minutes: int = Query(60, ge=1, le=10_080),
    limit: int = Query(200, ge=1, le=2000),
):
    src = Source(source) if source else None
    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    rows = store.history(metric, since=since, limit=limit, source=src)
    return JSONResponse(
        {
            "metric": metric,
            "source": source,
            "since_utc": since.isoformat(),
            "count": len(rows),
            "observations": [r.model_dump(mode="json") for r in rows],
        }
    )


@app.get("/coverage")
async def coverage():
    """What is actually arriving, and what is not."""
    return JSONResponse(
        {
            "as_of_utc": datetime.now(timezone.utc).isoformat(),
            "total_observations": store.total(),
            "by_metric": store.counts_by_metric(),
            "by_quality": store.quality_breakdown(),
            "feeds": [h.snapshot() for h in collector.health.values()],
        }
    )


@app.get("/probe")
async def probe():
    """
    Run the accessibility probe from this host.

    Results from Render will differ from results taken on a residential
    connection, which is the point of exposing it here.
    """
    return JSONResponse(await probe_all())


@app.get("/credentials")
async def credentials():
    """Report which credentials are configured. Never returns a value."""
    async with httpx.AsyncClient() as client:
        coinalyze_status = await coinalyze.check_access(client)
    return JSONResponse(
        {
            "coinalyze": coinalyze_status,
            "pushover_configured": bool(
                settings.pushover_token and settings.pushover_user
            ),
            "note": "values are never returned by this endpoint",
        }
    )


@app.get("/")
async def root():
    return {
        "service": "btc directional intelligence — data layer",
        "milestone": 1,
        "endpoints": [
            "/health", "/snapshot", "/snapshot.txt",
            "/observations?metric=", "/coverage", "/probe", "/credentials",
        ],
        "notice": "No trading account access. No orders. Observations only.",
    }
