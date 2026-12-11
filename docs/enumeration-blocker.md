# One-DEX historical enumeration — what the API will and will not do

Goal: for one Solana DEX, one quote asset and one fixed past week, enumerate
every pool eligible at the time, from creation records.

Probes run 2026-12-11 16:31 UTC against `pro-api.coingecko.com/api/v3`, Analyst key.

| request | result |
| --- | --- |
| `/onchain/networks/solana/dexes/raydium/pools?page=1` | 200, 20 pools, `pool_created_at` present |
| `...&page=200` | 200, pools created 2026-10-08 — ordering is not by date |
| `...&page=1000` | 200, pools created 2024-03-13 |
| `...&page=3000` | 200, pools created 2024-01-18 |
| `/onchain/networks/solana/pools?sort=pool_created_at_desc` | **400** — allowed sorts are `h24_volume_usd_desc`, `h24_tx_count_desc` only |
| `?created_after=2026-10-01` | 200 but ignored — first pool id identical to the unfiltered call |
| `?filter[pool_created_at][gte]=2026-10-01` | 200 but ignored, same first id |
| `?pool_created_after=2026-10-01T00:00:00Z` | 200 but ignored, same first id |

## Conclusion

The endpoint exposes `pool_created_at` per pool but offers no date filter and no
date sort, and the list is at least 3,000 pages deep (60,000+ pools) ordered by
volume. Enumerating "every pool created in week W" therefore requires scanning
the full list (unbounded, and still incomplete if the list is capped) or a
historical creation index the public API does not provide.

## What would unblock it

- A historical DEX creation table (Dune, Flipside, Bitquery) for Raydium, keyed
  by pool address and creation time.
- Or an RPC index of Raydium program account creation (millions of accounts).
- Or a different defensible population: all pools that traded in the window,
  from a dataset that records it.

Until then, the pool-level audit cannot be built honestly. The coin-level paired
audit in `data/audit.json` is what the available data supports, with limits stated.
