"""Paired audit: the same rule, dates and bankroll, run twice — once over every
token with usable history in the window, once over only those tradable on the
final day. Every token is accounted for, with a reason if excluded.
"""

import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from engine import Ledger

FEE, IMPACT, PARTICIPATION = 0.0005, 0.0025, 0.05
LOOK, HOLD, BANKROLL, MIN_DAYS = 7, 21, 1000.0, 30


def load(cache: pathlib.Path, cid: str):
    p = cache / f"{cid}.json"
    if not p.exists():
        return None, "no_file"
    d = json.loads(p.read_text())
    if d.get("error"):
        return None, f"api_{d['error']}"
    pr = d.get("prices") or []
    if len(pr) < MIN_DAYS:
        return None, "short_history"
    px = {int(t / 1000 // 86400): v for t, v in pr}
    vol = {int(t / 1000 // 86400): v for t, v in d.get("total_volumes", [])}
    return {"px": px, "vol": vol, "days": sorted(px)}, None


def run(series: dict, days: list[int]) -> dict:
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
        for pos in list(ledger.unresolved()):
            s = series[pos.mint]
            price = s["px"].get(exit_day)
            if price is None:
                prior = [d for d in s["days"] if d <= exit_day]
                price = s["px"][prior[-1]] if prior else pos.entry_price
                ledger.sell(pos, price, FEE, IMPACT, exit_day, tradable=False)
            else:
                vol = s["vol"].get(exit_day, 0)
                ledger.sell(pos, price, FEE, IMPACT, exit_day,
                            vol > 0 and pos.open_units * price <= PARTICIPATION * vol)
    marks = {m: s["px"][s["days"][-1]] for m, s in series.items()}
    end = ledger.equity(marks)
    return {"end_equity": round(end, 2),
            "return_pct": round((end / BANKROLL - 1) * 100, 2), **ledger.report()}


def load_replay(path: pathlib.Path):
    import gzip
    with gzip.open(path, "rt") as f:
        blob = json.load(f)
    series = {cid: {"px": {int(d): v for d, v in s["px"].items()},
                    "vol": {int(d): v for d, v in s["vol"].items()},
                    "days": sorted(int(d) for d in s["px"])}
              for cid, s in blob["series"].items()}
    return series, blob.get("excluded", {})


def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    ids = json.loads((root / "data" / "universe400.json").read_text())
    cache = root / "hist365p"
    replay = root / "data" / "replay" / "universe400.json.gz"
    series, excluded = {}, Counter()
    if cache.is_dir() and any(cache.iterdir()):
        for cid in ids:
            s, why = load(cache, cid)
            if s is None:
                excluded[why] += 1
            else:
                series[cid] = s
    elif replay.exists():
        series, why = load_replay(replay)
        excluded.update({k: 0 for k in []} or {})
        for reason in why.values():
            excluded[reason] += 1
        print(f"no history cache; replaying frozen inputs from {replay.name}", file=sys.stderr)
    else:
        sys.exit("no history: run src/fetch_365.py with COINGECKO_KEY, "
                 "or restore data/replay/universe400.json.gz")

    days = sorted({d for s in series.values() for d in s["days"]})
    end_day = days[-1]
    visible = {m: s for m, s in series.items() if end_day in s["px"]}
    missing = {m: s for m, s in series.items() if end_day not in s["px"]}

    a = run(series, days)
    b = run(visible, days)

    def bh(group):
        rets = [s["px"][s["days"][-1]] / s["px"][s["days"][0]] - 1 for s in group.values()]
        rets.sort()
        mean = sum(rets) / len(rets)
        median = rets[len(rets) // 2]
        return {"n": len(rets), "mean_pct": round(mean * 100, 2), "median_pct": round(median * 100, 2)}

    out = {
        "window": {"from": days[0], "to": end_day},
        "counts": {"usable": len(series), "visible_at_end": len(visible),
                   "missing_at_end": len(missing)},
        "excluded": dict(excluded),
        "strategy": {"all_tokens": a, "visible_only": b,
                     "gap_points": round(b["return_pct"] - a["return_pct"], 2)},
        "buy_and_hold": {"visible": bh(visible), "missing": bh(missing),
                         "all": bh(series)},
    }
    out["buy_and_hold"]["mean_gap_points"] = round(
        out["buy_and_hold"]["visible"]["mean_pct"] - out["buy_and_hold"]["missing"]["mean_pct"], 2)
    (root / "data" / "audit.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
