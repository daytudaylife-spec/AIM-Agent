"""Tests for core.paper_trading."""
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.paper_trading import PaperTradingEngine


def test_engine_init():
    # Clean slate: remove data files to test truly fresh engine
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json", "settings.json", "signals_log.json", "geopolitics.json", "watchlist.json", "recipients.json", "backtest.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    wallets = engine.get_wallets()
    assert wallets["cash"] == 0.0
    assert wallets["total_deposited"] == 0.0


def test_daily_credit_auto_1000():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    amt, msg = engine.add_daily_contribution()
    assert amt == 1000.0, f"Expected 1000.0, got {amt}"
    wallets = engine.get_wallets()
    assert wallets["cash"] == 1000.0
    # Try again - should be blocked
    amt2, msg2 = engine.add_daily_contribution()
    assert amt2 == 0.0
    assert "Already credited" in msg2


def test_daily_credit_custom():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    amt, msg = engine.add_daily_contribution(500.0)
    assert amt == 500.0
    wallets = engine.get_wallets()
    assert wallets["cash"] == 500.0


def test_auto_buy_100k_capital():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    # Auto trade is off by default
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is False, f"Expected False when auto_trade disabled, got {ok}: {msg}"
    # Now enable
    engine.set_auto_trade(True)
    # Add cash first - can_auto_buy: debit=500, price=100 => qty=5, cost=500, txn=2.5
    engine.portfolio["cash"] = 525.0
    engine.save()
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is True, f"Expected True when auto_trade enabled with cash, got {ok}: {msg}"
    wallets = engine.get_wallets()
    # Cash: 525 - (500 + 0.25 txn_cost) = 24.75
    assert abs(wallets["cash"] - 24.75) < 0.01, f"Expected cash 24.75, got {wallets['cash']}"
    assert wallets["invested"] == 500.0


def test_auto_buy_insufficient_cash():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 100.0  # not enough for ₹500 debit
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is False, f"Expected False with insufficient cash, got {ok}: {msg}"


def test_sell_position():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    # Auto buy: ₹500 debit buys qty = int(500/100) = 5 shares @ 100 = 500
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is True
    # Sell at price 110
    ok, msg = engine.sell_position("RELIANCE.NS", price=110.0)
    assert ok is True
    wallets = engine.get_wallets()
    # Cash: 24.75 + net proceeds (5*110 - 0.28 = 549.72) = 574.47
    # Let's verify state
    positions = engine.get_open_positions()
    assert len(positions) == 0, f"Expected no open positions, got {positions}"
    # The cash should have been restored partially
    assert wallets["cash"] > 0, "Cash should be positive after sell"


def test_trade_history():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    trades = engine.get_trade_history()
    assert len(trades) > 0
    assert trades[0]["type"] == "BUY"
    assert trades[0]["symbol"] == "RELIANCE.NS"


def test_set_auto_trade():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(False)
    assert engine.portfolio["auto_trade_enabled"] is False
    engine.set_auto_trade(True)
    assert engine.portfolio["auto_trade_enabled"] is True
