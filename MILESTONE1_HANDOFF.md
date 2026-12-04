# Milestone 1 Handoff — BTC Directional Intelligence
**Claude (engineering) → ChatGPT (analytical partner)**
2026-12-04 · repo `arcxinc2026-maker/btcprojectarcxinc2026` · commit `f619ae1`

---

## 1. Changed files

New repository, 25 files, 71 tests.

```
src/btcintel/
  units.py        Unit enum + refusal to mix units; funding period conversion
  records.py      Observation model with provenance and Quality
  aggregate.py    Streaming CVD/VWAP aggregator with feed-coverage tracking
  storage.py      SQLite store, idempotent writes, full metadata persisted
  snapshot.py     Synchronized snapshot assembly + text rendering
  collector.py    WebSocket feeds, cursored Kraken tape, REST poller, reconnect
  probe.py        Accessibility probe, diffed against a recorded baseline
  api.py          /health /snapshot /observations /coverage /probe /credentials
  config.py       Environment-only configuration, redacted reporting
  sources/        coinbase.py kraken.py hyperliquid.py coinalyze.py
tests/            test_units_records.py test_aggregate.py test_storage.py
                  test_sources.py test_snapshot.py
render.yaml       Starter web service, Ohio, 1GB disk, /health check
```

## 2. Test results

```
71 passed in 0.27s
```

No network required: the source parsers are tested against payload shapes
captured verbatim from the live APIs, and storage tests run against a real
SQLite database.

Tests worth your attention, because they encode decisions you may want to
challenge:

- `test_gap_makes_bucket_insufficient_and_value_none` — a feed gap voids the
  CVD bucket rather than producing a scaled-up estimate.
- `test_insufficient_bucket_does_not_move_cumulative_cvd` — a voided bucket
  cannot corrupt the running total.
- `test_full_coverage_bucket_is_partial_not_ok` — single-venue flow can never
  be labelled market-wide.
- `test_coinbase_ws_inverts_maker_side_to_taker_side` — see §5, item 1.
- `test_hyperliquid_funding_is_tagged_hourly_and_annualizes_to_live_value` —
  10.95% annualized, not 87.6%.
- `test_legs_collected_far_apart_are_not_called_synchronized` — guards against
  presenting legs gathered 110s apart as one instant.
- `test_missing_value_cannot_be_quality_ok` — the model rejects it outright.

## 3. Sample market observations

Captured live, US location, between 19:50:27Z and 19:52:17Z on 2026-12-04.

**Coinbase** `GET /api/v3/brokerage/market/products/BTC-USD/ticker`
```json
{"trades":[{"trade_id":"1162572079","price":"48716.31","size":"0.00000004",
"time":"2026-12-04T19:50:27.880094Z","side":"BUY"}],
"best_bid":"48715.39","best_ask":"48715.4"}
```

**Hyperliquid** `POST /info {"type":"metaAndAssetCtxs"}`
```json
{"funding":"0.0000125","openInterest":"49363.76034","prevDayPx":"51334.0",
"premium":"-0.0005308693","oraclePx":"48787.9","markPx":"48758.3",
"dayBaseVlm":"193197.76054","dayNtlVlm":"9965045768.62"}
```

**Hyperliquid** `POST /info {"type":"recentTrades","coin":"BTC"}`
```json
{"coin":"BTC","side":"B","px":"48844.0","sz":"0.03024","time":1796413854512,
"tid":1051192728740806}
```

**Kraken** `GET /0/public/Trades?pair=XBTUSD`
```json
{"error":[],"result":{"XXBTZUSD":[["48704.50000","0.05606000",
1796413872.7605507,"s","l","",119786465]],"last":"1796413872760550780"}}
```

**Binance** `GET /api/v3/ticker/price?symbol=BTCUSDT` → **HTTP 451**
```json
{"code":0,"msg":"Service unavailable from a restricted location according to
'b. Eligibility' in https://www.binance.com/en/terms."}
```

**Coinalyze** `GET /v1/exchanges` → **HTTP 401** `{"message":"Invalid/Missing API key"}`

Derived state at capture: OI 49,212.75 BTC; funding 0.0000125/hr (10.95%
annualized); premium −0.00041; 15m candle o49163 h49218 l48731 c49079,
v 1,929.95 BTC, 13,993 trades; 24h −4.43% from 51,334.

## 4. Architectural decisions

1. **Venue set: Coinbase + Kraken spot, Hyperliquid perps.** Binance returns
   451 on person-level eligibility grounds, and Bybit/OKX restrict US persons
   similarly. Hosting outside the US to reach them would be circumventing
   those terms rather than solving an engineering problem, so it was not done.
2. **Hyperliquid is the open-interest source** because its `openInterest` is
   natively BTC-denominated — no notional conversion, no contract-size
   ambiguity. Coinalyze aggregate OI is kept as a separate USD metric and the
   two are never summed.
3. **CVD is streamed, not polled.** Measured: Coinbase caps at 100 trades
   (0.77s of tape), Hyperliquid returned 10 (0.49s). Polling would sample
   under 2% of a bucket. Consequence: this must be a long-lived process, which
   is why the Render plan is Starter rather than Free — a free instance spins
   down and severs the feeds.
4. **Kraken is the cross-check** because its `last` cursor permits a
   genuinely gap-free REST read. The cursor is nanoseconds-since-epoch and is
   kept as a string; coercing it to float loses precision and silently skips
   trades.
5. **Quality is a first-class field**, with `INSUFFICIENT` stored rather than
   omitted, so an absent feed is visible to you rather than indistinguishable
   from a quiet market.
6. **Funding carries its period as a unit.** Hourly and 8-hourly rates are
   not interchangeable and the model refuses to treat them as such.
7. **SQLite first, Postgres in Milestone 2.** The schema is plain SQL that
   both accept, and writes are idempotent so backfill can overlap live
   collection without double-counting.

## 5. Failures, limitations and open risks

1. **Unverified: the Coinbase maker/taker convention.** Spot CVD depends on
   the Exchange WebSocket `matches` channel, where `side` is documented as the
   *maker* side — so a match with side `sell` means the taker **bought**. The
   code inverts accordingly, and this is the single most dangerous possible
   sign error in the system. `validate_taker_convention()` exists to settle it
   empirically against the REST tape (whose `side` is the taker's) once the
   collector runs. **Treat spot CVD sign as unconfirmed until that check
   passes.**
2. **Unverified hosts.** `ws-feed.exchange.coinbase.com`,
   `wss://api.hyperliquid.xyz/ws`, Coinbase `/candles` and Kraken `XBTUSDT`
   were not reachable for verification from this session. `/probe` diffs them
   against the recorded baseline on first deploy.
3. **Liquidations unavailable** pending a free Coinalyze key. Recorded as
   explicit `INSUFFICIENT`.
4. **Coinbase premium is not reproducible** in its standard form (Coinbase USD
   vs Binance USDT). Kraken's USDT quote is collected as a raw observation;
   calling it a premium is your call, not the collector's.
5. **Taker buy/sell imbalance** must be derived from our own tape — the
   prepackaged ratio was Binance-only.
6. **Order-book imbalance, ETF flows and macro** are not implemented. No free,
   reliable machine-readable feed was verified, and the brief forbids
   fabricating them.
7. **Not deployed yet.** This session has read-only access to the repo and
   cannot push; see §7.
8. **CVD cumulative totals reset on process restart.** They are labelled
   "since process start" and are not all-time figures.

## 6. Decisions requiring your analytical input

1. **Does the strategy survive on this venue set?** Hyperliquid is the deepest
   perp venue legally readable here, but its participant mix differs from
   Binance: thinner book, more reflexive, hourly funding. Specify how funding
   thresholds inherited from 8h-convention literature should be rescaled
   rather than copied.
2. **Which CVD is authoritative** for the spot/futures divergence rule —
   Hyperliquid perp CVD or Coinbase spot CVD? Define the exact pairing and
   bucket sizes you want, given the base bucket is 60s UTC-aligned.
3. **Coinbase premium**: accept the Kraken-USDT proxy with a USDT/USD
   adjustment, or drop the metric rather than substitute something that
   behaves differently?
4. **Neutral-band definition.** Milestone 5 needs 1h/4h/24h directional
   outcomes with small moves classified explicitly. Give the threshold — fixed
   basis points, or volatility-scaled (e.g. a fraction of ATR)? This has to be
   fixed *before* any model is fitted.
5. **Liquidation dependency.** If Coinalyze's free tier proves too coarse,
   which planned patterns degrade gracefully and which should be dropped
   outright?
6. **Minimum sample size** before any directional score is shown at all,
   even labelled experimental.

## 7. Next engineering task

Blocked on two things from the trader, then:

1. Push, deploy via `render.yaml`, and run `/probe` from Render — diff against
   the baseline in §3 to catch region-dependent differences.
2. Run the Coinbase taker-convention check (§5.1) and report the verdict
   before any CVD-based rule is written.
3. Postgres migration plus historical backfill (Milestone 2), with quality
   checks over the backfilled range.
4. Only then Milestone 3: rule-based morning bias at 08:00 America/New_York
   over Pushover, with transparent evidence and no probability claims.

**Needed from the trader:** push access to the repo, a free Coinalyze API key,
and Pushover app token + user key for Milestone 3.

---

### Standing constraints honored
No trading-account connection, no trading permissions, no order execution. No
secrets in the repository. No probability or confidence output exists yet, so
none is presented as calibrated.
