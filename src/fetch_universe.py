"""Rebuild the universe files from CoinGecko.

Needs COINGECKO_KEY in the environment. Nothing is written into the repo except
the resulting id lists, which are small and auditable.
"""

import json
import os
import pathlib
import sys
import time
import urllib.request

KEY = os.environ.get("COINGECKO_KEY")
BASE = "https://pro-api.coingecko.com/api/v3" if KEY else "https://api.coingecko.com/api/v3"
HEADERS = {"x-cg-pro-api-key": KEY} if KEY else {}


def get(path):
    req = urllib.request.Request(BASE + path, headers={**HEADERS, "User-Agent": "dead-pools/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    (root / "data").mkdir(exist_ok=True)

    coins = get("/coins/list?include_platform=true")
    sol = [c for c in coins if c.get("platforms", {}).get("solana")]
    (root / "data" / "sol_list.json").write_text(json.dumps(sol))
    print(f"solana tokens with an address: {len(sol)}")

    rows = []
    for page in (1, 2, 3):
        rows += get(f"/coins/markets?vs_currency=usd&category=solana-ecosystem"
                    f"&per_page=250&page={page}&order=market_cap_desc")
        time.sleep(2 if KEY else 8)
    (root / "data" / "markets250.json").write_text(json.dumps(rows))
    print(f"market rows: {len(rows)}")

    with_volume = [c["id"] for c in rows if (c.get("total_volume") or 0) > 0]
    listed = {c["id"] for c in rows}
    unlisted = [c["id"] for c in sol if c["id"] not in listed]
    (root / "data" / "universe.json").write_text(json.dumps({"alive": with_volume[:40], "dead": unlisted[:40]}))
    print(f"universe: {len(with_volume[:40])} alive, {len(unlisted[:40])} unlisted")
    print("note: 'unlisted' means no row on the market pages, not confirmed death")


if __name__ == "__main__":
    main()
