# Dead Pools

A survivorship-aware backtester for Solana. Run a rule twice: once on the tokens a screener shows you today, and once on every token that existed in the window — including the ones that stopped trading. The difference is the number nobody publishes.

**Status:** engine and audit built and reproducible. Web app, seeded strategies and the public scoreboard are next. Long Tail submission closes 15 Dec 2026.

## What it does

- One cash ledger. An order that could not have filled leaves cash untouched; it does not silently earn the price move.
- Simultaneous positions reconcile to one portfolio balance.
- A sale that could not happen is recorded as **unresolved** — recovered cash and assumed residual value kept apart, never merged into a return.
- Every excluded token is counted with a reason: no file, API error, or fewer than 30 usable days.

## Results (11 Dec 2026)

### Paired audit — 400 sampled Solana tokens, 365-day window

Same rule, same dates, same $1,000 bankroll, run twice. 341 tokens had at least 30 usable days; 114 were not tradable at the end.

| run | return |
| --- | --- |
| all tokens | −73.73% |
| only tokens still tradable at the end | −71.35% |
| **gap** | **2.38 points** |

Momentum's gap is small. That is a finding, not a failure: a rule that keeps rotating into whatever is alive wears the bias as a costume.

### Buy and hold, token by token, same window

| cohort | n | mean | median |
| --- | --- | --- | --- |
| visible at the end | 227 | −54.17% | −75.79% |
| not tradable by the end | 114 | −70.07% | −87.01% |
| all | 341 | −59.49% | −76.45% |

**Gap: 15.9 points on the mean, 11.2 on the median.** The bias lives in the universe; a churning strategy can hide it.

### Earlier 80-token check (superseded, kept for honesty)

Corrected momentum run with the ledger engine: −21.55% survivors vs −33.91% including the dead, a 12.4-point gap. The earlier −1.98% / −24.77% figures were produced by an engine that gave unfilled entries a return and compounded simultaneous positions wrongly; they are withdrawn.

## Method and limits

- Prices, volumes and coin lists: CoinGecko API.
- Launch dates are not available (`genesis_date` null for all 71 tokens checked), so eligibility uses first observed price, documented as a proxy.
- Fills are modelled, not observed: one participation rule (5% of that day's dollar volume), no order book.
- The universe is coin-level, not pool-level. CoinGecko's coverage gap — most newly traded Solana pool tokens are not in its coin list — biases the sample the other way, and the README says so.
- No live trading, no wallet, no keys in the repo.

## Reproduce

```bash
export COINGECKO_KEY=...        # Analyst plan; omit to use the public host slowly
python3 src/fetch_universe.py   # rebuild sol_list.json, markets250.json, universe.json
python3 src/fetch_365.py        # 365-day daily history for the universe
python3 src/audit.py            # paired audit, writes data/audit.json
python3 -m pytest -q tests/     # four money invariants
```

## Licence

MIT.
