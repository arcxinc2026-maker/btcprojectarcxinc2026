# Historical data availability audit

Verified 2026-12-04 from a US location. Every status below is an observed
HTTP response or a real file decoded, not a documentation claim.

---

## Headline finding: historical CVD is reconstructable

This **corrects** the Milestone 1 conclusion that CVD could only be captured
live.

The Binance public archive (`data.binance.vision`) is a static dataset served
from S3. It is reachable from the US and returns **200** — unlike the live
Binance API, which returns **451** on eligibility grounds. The archive's kline
files carry 12 columns, and column 9 is `taker_buy_base_volume`, denominated
in BTC. Given candle volume `V` and taker-buy volume `B`:

```
taker_sell = V - B
cvd_delta  = B - (V - B) = 2B - V
```

Verified against real decoded rows from `BTCUSDT-1h-2017-08.zip`:

| open_time (UTC) | volume | taker_buy_base | cvd_delta | buy ratio |
|---|---|---|---|---|
| 2017-08-17 04:00 | 47.181009 | 35.160503 | **+23.139997** | 0.7452 |
| 2017-08-17 05:00 | 23.234916 | 21.448071 | **+19.661226** | 0.9231 |
| 2017-08-24 18:00 | 52.315975 | 21.287752 | **−9.740471** | 0.4069 |

**Important qualification.** This is *candle-resolution net taker flow*, not
tick-by-tick CVD. On 1m candles the two are close for research purposes but
they are not the same object, and every loaded row is tagged
`cvd_resolution = "candle"` so the distinction cannot quietly disappear. If
tick-exact CVD is later required, `aggTrades` archives carry per-trade
`isBuyerMaker` flags at far larger file sizes.

**Venue caveat for the analytical partner.** This is Binance's order flow.
Binance is not a venue this account can trade on, so research venue and
execution venue differ. Whether Binance flow predicts moves tradeable on
Hyperliquid is an empirical question that the research must answer rather
than assume.

## What the archive contains

| Dataset | Path | Granularity | Starts | Status |
|---|---|---|---|---|
| Spot klines | `data/spot/monthly/klines/BTCUSDT/{1m,5m,15m,1h,4h,1d}/` | monthly zip | **2017-08** | **Verified 200** |
| Futures UM klines | `data/futures/um/monthly/klines/BTCUSDT/` | monthly zip | — | Prefix verified |
| Funding rate | `data/futures/um/monthly/fundingRate/BTCUSDT/` | monthly zip | — | Prefix verified |
| Open interest | `data/futures/um/daily/metrics/BTCUSDT/` | daily zip, ~12 KB | **2020-09-01** | **Verified 200** |
| Order book depth | `data/futures/um/daily/bookDepth/` | daily | — | Prefix verified |
| Tick trades | `.../aggTrades/`, `.../trades/` | monthly + daily | — | Prefix verified |
| **Liquidations** | — | — | — | **Absent from the archive** |

Current through at least **2026-10** (`BTCUSDT-1h-2026-10.zip`, 43,248 bytes,
HTTP 200).

Both spot and futures klines carry taker-buy volume, so **spot CVD and
futures CVD are both reconstructable**, which is what Experiment D needs.

## What is still missing

1. **Liquidations.** Not published in the Binance archive at either monthly or
   daily granularity. The only verified route remains Coinalyze
   (`/v1/liquidation-history`), which returned **401 Invalid/Missing API key**
   — reachable from the US, free key required. This keeps Experiment C
   conditional, as specified.
2. **Hyperliquid history.** `candleSnapshot` serves a limited window and there
   is no bulk archive. Hyperliquid can therefore anchor live collection and
   execution reference, but not a multi-year backtest.
3. **ETF flows and macro.** No free, verified, machine-readable feed found.
   Not fabricated; simply absent.
4. **Coinbase and Kraken deep history.** Their REST candle endpoints are
   paginated and rate-limited rather than bulk-downloadable. Usable for
   cross-venue checks over short windows, not for the primary multi-year study.

## Timestamp hazard found

Binance switched the archive's epoch fields from **milliseconds to
microseconds** during 2025, so files of both vintages coexist. A loader that
assumes one unit silently places 2025+ data in **1970**. The loader detects
the unit per file by magnitude; a regression test covers both vintages.

## Volume estimate for a 2021-01 → 2026-11 study

| Dataset | Files | Approx. size |
|---|---|---|
| Spot 1h | 71 | ~3 MB |
| Spot 1m (execution timing) | 71 | ~180 MB |
| Futures UM 1h | 71 | ~3 MB |
| Futures UM 1m | 71 | ~180 MB |
| Funding rate | 71 | <1 MB |
| Open interest (daily) | ~2,160 | ~26 MB |

Monthly files keep the file count low; only open interest is daily-only.

## Current blocker

This session's container has no network route to `data.binance.vision` (all
requests return HTTP 000; the egress allowlist covers package registries and
GitHub only). The audit above was performed through the browser on the
operator's Mac.

Moving ~400 MB through the conversation is not viable — and a round-trip of
one file through base64 already produced a CRC mismatch, which is reason
enough not to trust that path for research data.

Resolution options, in order of preference:

1. **Browser-driven download to the Mac**, then direct file transfer into the
   container. No terminal use, no token cost for the data, no corruption risk.
2. **Allow container network egress** to `data.binance.vision`, after which
   the fetch is a single scripted step.
3. **One shell command** run locally to populate a data directory.

Until one of these is in place, the loader and labelling code are tested
against decoded real rows and synthetic fixtures, and no backtest numbers are
reported — rather than reporting results from a partial sample.
