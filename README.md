# Dead Pools

A survivorship-aware backtester for Solana. You backtest a strategy twice: once on the pairs a screener shows you today, and once on everything that existed in the period — including the tokens that died. The difference is the number nobody publishes.

**Status:** in progress. Engine and first cohort measurement are here; the web app, rule picker and public scoreboard are being built for the Long Tail submission (closes 15 Dec 2026).

## Why

Every Solana backtest you have seen was run on tokens that still trade, because that is what a screener lists. Tokens that rugged, died or were delisted are absent — and they are disproportionately losers. The result is a strategy that looks profitable because its failures were deleted.

Survivorship bias is well understood in equities (CRSP, Norgate) and documented for crypto data generally. What is missing is a tool that treats the dead as part of the universe by default, checks whether an order could actually have filled, and states a verdict.

## First measurement (11 Dec 2026)

Sample: 80 Solana tokens from CoinGecko — 40 that still have market data and 40 that no longer do. 90 days of hourly prices, equal weight.

Buy and hold over the window:

| cohort | n | mean | median | wiped out (< -90%) |
| --- | --- | --- | --- | --- |
| survivors | 40 | −17.4% | −18.2% | 0 |
| dead / unlisted | 36 | −47.8% | −48.7% | 3 |
| all | 76 | −31.8% | −37.5% | 3 |

Momentum rule, 7-day lookback, 7-day hold, 5 bps per side:

- survivors only: **−1.98%**
- including the dead: **−24.77%**

Four tokens in the dead cohort had no price history at all and were excluded; counting them as total losses moves the "all" mean to −35.2%. That range, not a single figure, is the honest result.

## Cohort check (365-day history, daily bars)

Cohorts frozen by first observed price before outcomes were examined: A = 180–365 days old, B = 30–180 days old. Same rule: $1,000 order, 21-day hold, 5 bps fee, 25 bps impact, a trade is a **no-fill** when the order exceeds 5% of that day's dollar volume, and a 10% haircut is applied when the exit day is not tradable.

| cohort | n | mean | median | no-fill entries | no-fill exits | unrecoverable |
| --- | --- | --- | --- | --- | --- | --- |
| A (older) | 61 | +29.97% | −12.50% | 31 | 33 | 1 |
| B (newer) | 13 | −52.14% | −99.12% | 2 | 8 | 1 |

Two things worth reading carefully. The **median** falls from −12.5% to −99.1% between cohorts, which is the survivorship story. And **half of the older cohort could not absorb a $1,000 order** without exceeding 5% of a day's volume — a liquidity finding that a price-only backtest hides entirely.

## Method, and what it does not claim

- Prices, market caps and volumes come from CoinGecko's public API.
- Launch dates are not available for most of these tokens (`genesis_date` was null for all 71 fetched), so cohorts use first observed price as a documented proxy.
- Fills are modelled, not observed: no order book, no slippage curve, one participation rule.
- No live trading, no wallet, no keys.

## Run it

```bash
python3 src/fetch_hist.py     # 90-day hourly history for the sample
python3 src/backtest.py       # buy-and-hold and momentum, both universes
python3 src/fetch_365.py      # 365-day daily history
python3 src/cohorts.py        # cohort check with fills and no-fills
```

CoinGecko's public limit is roughly one request every 10–15 seconds; the fetches cache to disk and resume.

## Next

- Widen the universe beyond 80 tokens.
- Rule picker with published, seed strategies.
- Public scoreboard: survival-adjusted return and a Real / Fragile / Fake verdict per strategy.
- Three-minute demo where a judge submits a rule and watches the gap appear.
