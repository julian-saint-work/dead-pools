import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from engine import Ledger

def test_unfilled_buy_leaves_cash_untouched():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    ok = L.buy("A", price=2.0, size=500.0, fee=0.0005, impact=0.0025, day=1, tradable=False)
    assert ok is False
    assert L.cash == 1000.0
    assert L.equity({"A": 2.0}) == 1000.0
    assert L.unfilled_orders[0]["reason"] == "not tradable"

def test_two_simultaneous_positions_reconcile():
    # 50/50, one doubles and one goes to zero: portfolio flat before costs.
    L = Ledger(start_cash=1000.0, cash=1000.0)
    assert L.buy("WIN", 1.0, 500.0, 0.0, 0.0, 1, True)
    assert L.buy("LOSE", 1.0, 500.0, 0.0, 0.0, 1, True)
    assert L.cash == 0.0
    assert L.sell("WIN", 2.0, 0.0, 0.0, 2, True)      # 1000 back
    assert L.cash == 1000.0
    assert L.sell("LOSE", 0.0, 0.0, 0.0, 2, True)     # zero back
    assert L.cash == 1000.0
    assert round(L.equity({}), 2) == 1000.0

def test_failed_sale_is_unresolved_not_a_price():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    assert L.buy("X", 1.0, 500.0, 0.0, 0.0, 1, True)
    ok = L.sell("X", 0.8, 0.0, 0.0, 3, tradable=False)
    assert ok is False
    r = L.report()
    assert r["unresolved"] == 1
    assert r["cash"] == 500.0
    assert r["assumed_value"] == 500.0 * 0.8      # labelled, not realised

def test_costs_are_charged_once():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    L.buy("A", 1.0, 100.0, fee=0.001, impact=0.001, day=1, tradable=True)
    spent = 1000.0 - L.cash
    assert round(spent, 4) == round(100.0 * 1.002, 4)
