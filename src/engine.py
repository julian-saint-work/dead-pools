"""Portfolio engine with explicit cash and unit accounting.

Invariants, each enforced by tests/test_engine.py:

  1. A flat round trip with a 0.2% entry fee and no exit cost returns 99.98% of
     the cash spent — the fee is charged once, on the notional, in cash.
  2. An unfilled buy leaves cash untouched and earns nothing.
  3. Two simultaneous positions reconcile to one portfolio balance.
  4. A sale that could not happen leaves the position unresolved: units stay
     open, recovered cash and assumed residual value are reported separately.
  5. A second buy on the same mint never overwrites an unresolved position.

Units and cash are tracked separately, and every fill carries its own id, so a
mint can hold several lots at once.
"""

from dataclasses import dataclass, field


@dataclass
class Position:
    lot: int
    mint: str
    units: float
    spent: float          # notional, excluding fee
    fee_paid: float
    entry_price: float
    entry_day: int
    resolved: bool = False
    exit_day: int | None = None
    recovered: float = 0.0
    assumed_residual: float = 0.0

    @property
    def open_units(self) -> float:
        return 0.0 if self.resolved else self.units


@dataclass
class Ledger:
    start_cash: float
    cash: float
    positions: list[Position] = field(default_factory=list)
    filled: list[dict] = field(default_factory=list)
    unfilled: list[dict] = field(default_factory=list)
    _lot: int = 0

    def buy(self, mint: str, price: float, notional: float, fee: float, impact: float,
            day: int, tradable: bool) -> Position | None:
        exec_price = price * (1 + impact)
        fee_cash = notional * fee
        total = notional + fee_cash
        if not tradable or notional <= 0 or total > self.cash + 1e-9:
            self.unfilled.append({
                "mint": mint, "day": day, "notional": round(notional, 4),
                "reason": "not tradable" if not tradable else "insufficient cash",
            })
            return None
        self.cash -= total
        units = notional / exec_price
        self._lot += 1
        pos = Position(lot=self._lot, mint=mint, units=units, spent=notional,
                       fee_paid=fee_cash, entry_price=exec_price, entry_day=day)
        self.positions.append(pos)
        self.filled.append({"side": "buy", "lot": pos.lot, "mint": mint, "day": day,
                            "notional": round(notional, 4), "fee": round(fee_cash, 4),
                            "units": round(units, 8), "price": exec_price})
        return pos

    def sell(self, pos: Position, price: float, fee: float, impact: float,
             day: int, tradable: bool) -> bool:
        if pos.resolved:
            return False
        if not tradable:
            pos.assumed_residual = pos.open_units * price
            return False
        exec_price = price * (1 - impact)
        gross = pos.open_units * exec_price
        fee_cash = gross * fee
        self.cash += gross - fee_cash
        pos.resolved = True
        pos.exit_day = day
        pos.recovered = gross - fee_cash
        self.filled.append({"side": "sell", "lot": pos.lot, "mint": pos.mint, "day": day,
                            "gross": round(gross, 4), "fee": round(fee_cash, 4),
                            "proceeds": round(pos.recovered, 4), "price": exec_price})
        return True

    def equity(self, marks: dict[str, float]) -> float:
        return self.cash + sum(p.open_units * marks.get(p.mint, p.entry_price) for p in self.positions)

    def open_units(self, mint: str) -> float:
        return sum(p.open_units for p in self.positions if p.mint == mint)

    def assumed_value(self) -> float:
        return sum(p.assumed_residual for p in self.positions if not p.resolved)

    def unresolved(self) -> list[Position]:
        return [p for p in self.positions if not p.resolved]

    def report(self) -> dict:
        return {
            "start_cash": round(self.start_cash, 2),
            "cash": round(self.cash, 2),
            "filled": len(self.filled),
            "unfilled": len(self.unfilled),
            "unresolved_lots": len(self.unresolved()),
            "open_units": round(sum(p.open_units for p in self.positions), 8),
            "assumed_value": round(self.assumed_value(), 4),
            "fees_paid": round(sum(f["fee"] for f in self.filled if f["side"] == "buy")
                               + sum(f["fee"] for f in self.filled if f["side"] == "sell"), 4),
        }
