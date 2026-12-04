# BTC Directional Intelligence — data layer

Bitcoin market-data collection with explicit provenance and quality metadata.
The trader is the human; this system never touches a trading account and
places no orders.

**Status: Milestone 1.** Data collection with timestamped records, tests, and
machine-readable endpoints. There is deliberately no bias engine, no
probability output and no notification yet — those depend on data that has to
be proven first.

## Verified source accessibility

Probed live on 2026-12-04 from a US location. Every status below is an
observed response, not a documentation claim.

| Source | Status | Role |
|---|---|---|
| Coinbase Advanced (BTC-USD spot) | 200, no auth | Spot quote; spot CVD via Exchange WebSocket |
| Kraken (XBT/USD spot) | 200, no auth | Independent spot tape; gap-free via `last` cursor |
| Hyperliquid (BTC-PERP) | 200, no auth | **BTC-native open interest**, funding, premium, candles, futures CVD |
| Coinalyze | 401 without key | Liquidations and cross-venue aggregate OI |
| Binance | **451** restricted location | Not used |
| Bybit / OKX | not adopted | US-person eligibility restrictions |

Binance returns `451` citing *"b. Eligibility"* in its terms. That is a
person-level restriction rather than incidental IP geofencing, so this project
does not route around it by hosting elsewhere.

## Two measurements that shaped the design

**1. CVD cannot be polled.** The REST "recent trades" endpoints return well
under a second of tape — Coinbase caps at 100 trades (0.77s measured);
Hyperliquid returned 10 (0.49s). A 60-second poll would build CVD from under
2% of trades, producing a number that is wrong rather than noisy. So spot and
futures CVD come from persistent WebSocket feeds, and any bucket overlapping a
feed gap is recorded `INSUFFICIENT` instead of being scaled up from a partial
sample. Kraken is the exception: its cursor allows a genuinely continuous REST
read, which makes it the cross-check.

**2. Hyperliquid funds hourly, not 8-hourly.** Binance and Bybit charge
funding every 8 hours, and most published funding thresholds assume that. The
raw rates differ by a factor of eight, so funding is tagged `RATE_PER_HOUR`
and annualized before any comparison. The live 0.0000125/hr is 10.95%
annualized; read as an 8h rate it would appear as 87.6%.

## Honesty mechanisms

These are enforced in code and covered by tests, not left to convention.

- Every stored number is an `Observation` carrying source, symbol, contract
  type, unit, market timestamp, ingest timestamp, quality and a reason.
- `Quality` is `OK`, `PARTIAL` (real but not market-wide), `STALE` (past its
  freshness budget) or `INSUFFICIENT` (cannot be measured). A missing value
  can never be `OK` — the model rejects it.
- Gaps are stored as explicit `INSUFFICIENT` records. A missing liquidation
  feed appears in the data rather than as silence.
- Units cannot be mixed: adding BTC to USD, or a contract count to a coin
  count, raises rather than guessing.
- `/snapshot` reports `synchronized: false` when its legs were gathered too
  far apart, with the actual spread in seconds.
- Single-venue flow tops out at `PARTIAL`. Nothing is promoted to a
  market-wide assertion.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `/health` | Feed connection state, reconnects, counts, config (secrets redacted) |
| `/snapshot` | Synchronized snapshot with per-field provenance and quality |
| `/snapshot.txt` | The same, human-readable |
| `/observations?metric=…` | Raw stored observations, filterable by source and window |
| `/coverage` | Which metrics are arriving and which are not |
| `/probe` | Live accessibility probe from the host, diffed against the baseline above |
| `/credentials` | Which credentials are configured (never their values) |

## Running

```bash
pip install -r requirements.txt
PYTHONPATH=src uvicorn btcintel.api:app --reload
PYTHONPATH=src python -m btcintel.probe     # accessibility report
python -m pytest -q                          # 71 tests, no network needed
```

## Configuration

All configuration is environment variables; see `.env.example`. No secret is
read from or written to a file in this repository.

`COINALYZE_API_KEY` is required for liquidations. Without it the collector
runs and records those metrics as `INSUFFICIENT` with the reason attached.

## Deployment

`render.yaml` provisions a Starter web service in Ohio with a 1 GB persistent
disk. Starter rather than Free is deliberate: a free instance spins down when
idle and would sever the WebSocket feeds. Cost is $7/month for the service
plus $0.25/GB for the disk; adding Starter Postgres in Milestone 2 brings it
to roughly $13/month.

## Scope limits

No trading-account connection, no API trading permissions, no order
execution. Confidence or score outputs, once they exist, will be labelled
experimental directional scores and will not be presented as calibrated
probabilities until out-of-sample validation says otherwise.
