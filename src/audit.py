"""Paired audit: the same rule, the same dates, the same money — once over
every token with history in the window, once over only those still alive at the
end of it. The difference is the survivorship effect.

Every token is accounted for: included, or excluded with a reason.
"""

import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from engine import Ledger

FEE = 0.0005
IMPACT = 0.0025
PARTICIPATION = 0.05
LOOK = 7
HOLD = 21
BANKROLL = 1000.0
MIN_DAYS = 30


def load(cache: pathlib.Path, cid: str):
    p = cache / f"{cid}.json"
    if not p.exists():
        return None, "no file"
    d = json.loads(p.read_text())
    if d.get("error"):
        return None, f"api {d['error']}"
    pr = d.get("prices") or []
    if len(pr) < MIN_DAYS:
        return None, f"only {len(pr)} points"
    px = {int(t / 1000 // 86400): v for t, v in pr}
    vol = {int(t / 1000 // 86400): v for t, v in d.get("total_volumes", [])}
    return {"px": px, "vol": vol, "days": sorted(px)}, None


def run(series: dict, window: tuple[int, int]) -> dict:
    start_day, end_day = window
    days = [d for d in range(start_day, end_day + 1)]
    ledger = Ledger(start_cash=BANKROLL, cash=BANKROLL)
    for i in range(LOOK, len(days) - 1, HOLD):
        day = days[i]
        scored = []
        for mint, s in series.items():
            hist = [s["px"].get(d) for d in days[i - LOOK:i]]
            if any(v is None for v in hist) or day not in s["px"]:
                continue
            r = hist[-1] / hist[0] - 1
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
            ledger.buy(mint, s["px"][day], slice_cash, FEE, IMPACT, day,
                       vol > 0 and slice_cash <= PARTICIPATION * vol)
        exit_day = days[min(i + HOLD, len(days) - 1)]
        for mint in list(ledger.positions):
            pos = ledger.positions[mint]
            if pos.resolved:
                continue
            s = series[mint]
            price = s["px"].get(exit_day)
            if price is None:
                prior = [d for d in s["days"] if d <= exit_day]
                price = s["px"][prior[-1]] if prior else pos.entry_price
                ledger.sell(mint, price, FEE, IMPACT, exit_day, tradable=False)
            else:
                vol = s["vol"].get(exit_day, 0)
                ledger.sell(mint, price, FEE, IMPACT, exit_day,
                            vol > 0 and pos.units * price <= PARTICIPATION * vol)
    marks = {m: s["px"][s["days"][-1]] for m, s in series.items()}
    end = ledger.equity(marks)
    return {"end_equity": round(end, 2), "return_pct": round((end / BANKROLL - 1) * 100, 2), **ledger.report()}


def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    ids = json.loads((root / "data" / "universe400.json").read_text())
    cache = root / "hist365p"
    series, excluded = {}, Counter()
    for cid in ids:
        s, why = load(cache, cid)
        if s is None:
            excluded[why.split(" ")[0]] += 1
            continue
        series[cid] = s

    all_days = sorted({d for s in series.values() for d in s["days"]})
    window = (all_days[0], all_days[-1])
    end_day = window[1]
    alive = {m: s for m, s in series.items() if end_day in s["px"]}
    dead = {m: s for m, s in series.items() if end_day not in s["px"]}

    a = run(series, window)
    b = run(alive, window)
    out = {
        "window": {"from": window[0], "to": window[1]},
        "tokens": {"usable": len(series), "visible_at_end": len(alive), "not_visible": len(dead)},
        "excluded": dict(excluded),
        "all_tokens": a,
        "survivors_only": b,
        "gap_points": round(b["return_pct"] - a["return_pct"], 2),
    }
    (root / "data" / "audit.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
