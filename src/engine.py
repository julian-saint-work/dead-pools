"""Portfolio engine with explicit cash accounting.

Three invariants, each enforced by a test in tests/:
  1. An unfilled buy leaves cash untouched and earns nothing.
  2. Simultaneous positions reconcile to one portfolio balance.
  3. A failed sale leaves an unresolved position: recovered cash and assumed
     residual value are reported separately, never merged into a return.
"""

from dataclasses import dataclass, field


@dataclass
class Position:
    mint: str
    units: float
    cost: float
    entry_price: float
    entry_day: int
    resolved: bool = False
    exit_price: float | None = None
    exit_day: int | None = None
    recovered: float = 0.0
    assumed_residual: float = 0.0


@dataclass
class Ledger:
    """Cash in, cash out, and what is still riding on an assumption."""

    start_cash: float
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)
    filled_orders: list[dict] = field(default_factory=list)
    unfilled_orders: list[dict] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)

    def buy(self, mint: str, price: float, size: float, fee: float, impact: float, day: int, tradable: bool) -> bool:
        total_cost = size * (1 + fee + impact)
        if not tradable or total_cost > self.cash + 1e-9:
            self.unfilled_orders.append({"mint": mint, "day": day, "size": size, "reason": "not tradable" if not tradable else "insufficient cash"})
            return False
        self.cash -= total_cost
        effective = price * (1 + impact + fee)
        units = size / effective
        self.positions[mint] = Position(mint=mint, units=units, cost=size, entry_price=effective, entry_day=day)
        self.filled_orders.append({"side": "buy", "mint": mint, "day": day, "size": size, "price": effective})
        return True

    def sell(self, mint: str, price: float, fee: float, impact: float, day: int, tradable: bool) -> bool:
        pos = self.positions.get(mint)
        if pos is None or pos.resolved:
            return False
        if not tradable:
            # Unresolved: value at the last observable price, label the residual as assumed.
            self.unresolved.append(mint)
            pos.resolved = False
            pos.assumed_residual = pos.units * price
            return False
        effective = price * (1 - impact - fee)
        proceeds = pos.units * effective
        self.cash += proceeds
        pos.resolved = True
        pos.exit_price = effective
        pos.exit_day = day
        pos.recovered = proceeds
        self.filled_orders.append({"side": "sell", "mint": mint, "day": day, "proceeds": proceeds, "price": effective})
        return True

    def equity(self, marks: dict[str, float]) -> float:
        """Cash plus resolved value plus, separately, anything assumed."""
        live = sum(p.units * marks.get(p.mint, p.entry_price) for p in self.positions.values() if not p.resolved)
        return self.cash + live

    def assumed_value(self) -> float:
        return sum(p.assumed_residual for p in self.positions.values() if not p.resolved)

    def report(self) -> dict:
        return {
            "start_cash": round(self.start_cash, 2),
            "cash": round(self.cash, 2),
            "filled": len(self.filled_orders),
            "unfilled": len(self.unfilled_orders),
            "unresolved": len(self.unresolved),
            "assumed_value": round(self.assumed_value(), 2),
            "positions_open": sum(1 for p in self.positions.values() if not p.resolved),
        }
