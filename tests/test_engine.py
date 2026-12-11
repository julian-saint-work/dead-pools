import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from engine import Ledger

def test_flat_round_trip_charges_fee_once():
    # $100 notional, 0.2% entry, free exit, flat price: 1000 -> 999.80
    L = Ledger(start_cash=1000.0, cash=1000.0)
    pos = L.buy("A", 1.0, 100.0, fee=0.002, impact=0.0, day=1, tradable=True)
    assert abs(L.cash - 899.8) < 1e-9        # notional plus fee left the account
    assert abs(pos.units - 100.0) < 1e-9
    assert L.sell(pos, 1.0, fee=0.0, impact=0.0, day=2, tradable=True)
    assert abs(L.cash - 999.8) < 1e-9

def test_flat_round_trip_rounds_to_the_cent():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    pos = L.buy("A", 2.0, 250.0, fee=0.001, impact=0.001, day=1, tradable=True)
    L.sell(pos, 2.0, fee=0.001, impact=0.001, day=2, tradable=True)
    # both legs cost 0.2% in total -> 1000 - 1.0 = 999.0
    assert abs(L.cash - 999.0) < 0.01

def test_unfilled_buy_leaves_cash_untouched():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    assert L.buy("A", 2.0, 500.0, 0.0005, 0.0025, day=1, tradable=False) is None
    assert L.cash == 1000.0
    assert L.equity({"A": 2.0}) == 1000.0
    assert L.unfilled[0]["reason"] == "not tradable"

def test_two_simultaneous_positions_reconcile():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    w = L.buy("WIN", 1.0, 500.0, 0.0, 0.0, 1, True)
    l = L.buy("LOSE", 1.0, 500.0, 0.0, 0.0, 1, True)
    assert L.cash == 0.0
    L.sell(w, 2.0, 0.0, 0.0, 2, True)
    assert abs(L.cash - 1000.0) < 1e-9
    L.sell(l, 0.0, 0.0, 0.0, 2, True)
    assert abs(L.cash - 1000.0) < 1e-9
    assert L.equity({}) == 1000.0

def test_failed_sale_leaves_units_open_and_labelled():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    p = L.buy("X", 1.0, 500.0, 0.0, 0.0, 1, True)
    assert L.sell(p, 0.8, 0.0, 0.0, 3, tradable=False) is False
    assert L.open_units("X") == 500.0          # units did not vanish
    assert p.resolved is False
    assert L.assumed_value() == 500.0 * 0.8
    assert L.cash == 500.0

def test_second_buy_does_not_overwrite_unresolved_lot():
    L = Ledger(start_cash=1000.0, cash=1000.0)
    first = L.buy("X", 1.0, 300.0, 0.0, 0.0, 1, True)
    L.sell(first, 1.0, 0.0, 0.0, 2, tradable=False)   # unresolved
    second = L.buy("X", 1.0, 200.0, 0.0, 0.0, 3, True)
    assert first is not second
    assert L.open_units("X") == 500.0
    assert len(L.positions) == 2
