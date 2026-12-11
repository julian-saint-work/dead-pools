"""Momentum backtest with a single portfolio ledger.

Rebalance every `hold` days into the top half of eligible mints by trailing
return, equal weight, only names with positive momentum. The portfolio return
for a period is the weighted sum of its positions' returns, applied to equity
once. Unfilled entries stay in cash. Unresolved exits are listed separately.
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from engine import Ledger


def load_series(cache: pathlib.Path, cid: str):
    p = cache / f"{cid}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    if not d.get("prices"):
        return None
    px = {int(t / 1000 // 86400): v for t, v in d["prices"]}
    vol = {int(t / 1000 // 86400): v for t, v in d.get("total_volumes", [])}
    return {"px": px, "vol": vol, "days": sorted(px)}


def run(cache: pathlib.Path, universe: list[str], *, bankroll=1000.0, look=7, hold=21,
        fee=0.0005, impact=0.0025, participation=0.05) -> dict:
    series = {c: s for c in universe if (s := load_series(cache, c))}
    if not series:
        return {"error": "no series"}
    alldays = sorted({d for s in series.values() for d in s["days"]})
    ledger = Ledger(start_cash=bankroll, cash=bankroll)
    periods = 0

    for i in range(look, len(alldays) - 1, hold):
        day = alldays[i]
        scored = []
        for mint, s in series.items():
            window = [s["px"].get(d) for d in alldays[i - look:i]]
            if any(v is None for v in window) or day not in s["px"]:
                continue
            r = window[-1] / window[0] - 1
            if r > 0:
                scored.append((r, mint))
        if not scored:
            continue
        scored.sort(reverse=True)
        picks = [m for _, m in scored[: max(1, len(scored) // 2)]]
        slice_cash = ledger.cash / len(picks)
        for mint in picks:
            s = series[mint]
            vol = s["vol"].get(day, 0)
            tradable = vol > 0 and slice_cash <= participation * vol
            ledger.buy(mint, s["px"][day], slice_cash, fee, impact, day, tradable)
        periods += 1

        exit_day_idx = min(i + hold, len(alldays) - 1)
        exit_day = alldays[exit_day_idx]
        for mint in list(ledger.positions):
            pos = ledger.positions[mint]
            if pos.resolved:
                continue
            s = series[mint]
            price = s["px"].get(exit_day)
            vol = s["vol"].get(exit_day, 0)
            if price is None:
                last = [d for d in s["days"] if d <= exit_day]
                price = s["px"][last[-1]] if last else pos.entry_price
                ledger.sell(mint, price, fee, impact, exit_day, tradable=False)
            else:
                tradable = vol > 0 and pos.units * price <= participation * vol
                ledger.sell(mint, price, fee, impact, exit_day, tradable)

    marks = {m: s["px"][s["days"][-1]] for m, s in series.items()}
    end = ledger.equity(marks)
    return {
        "bankroll": bankroll,
        "end_equity": round(end, 2),
        "return_pct": round((end / bankroll - 1) * 100, 2),
        "periods": periods,
        **ledger.report(),
    }


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[1]
    uni = json.loads((root / "data" / "universe.json").read_text())
    for name, group in (("survivors", uni["alive"]), ("all", uni["alive"] + uni["dead"])):
        r = run(root / "hist", group)
        print(name, json.dumps(r))
