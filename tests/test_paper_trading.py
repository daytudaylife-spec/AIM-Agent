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


def test_get_daily_realized_pnl_empty():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    assert engine.get_daily_realized_pnl() == 0.0


def test_check_daily_limits_loss_hit():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    engine.trades.append({
        "type": "SELL",
        "symbol": "RELIANCE.NS",
        "price": 90.0,
        "pnl": -600.0,
        "date": today,
        "reason": "Stop Loss Hit",
        "status": "CLOSED"
    })
    engine.save()

    allowed, msg = engine.check_daily_limits(daily_loss_limit=500.0, daily_profit_target=1000.0)
    assert allowed is False
    assert "Daily loss limit" in msg


def test_check_daily_limits_profit_hit():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    engine.trades.append({
        "type": "SELL",
        "symbol": "RELIANCE.NS",
        "price": 110.0,
        "pnl": 1200.0,
        "date": today,
        "reason": "Target Hit",
        "status": "CLOSED"
    })
    engine.save()

    allowed, msg = engine.check_daily_limits(daily_loss_limit=500.0, daily_profit_target=1000.0)
    assert allowed is False
    assert "Daily profit target" in msg


def test_check_daily_limits_within_bounds():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    engine.trades.append({
        "type": "SELL",
        "symbol": "RELIANCE.NS",
        "price": 105.0,
        "pnl": 200.0,
        "date": today,
        "reason": "Manual Exit",
        "status": "CLOSED"
    })
    engine.save()

    allowed, msg = engine.check_daily_limits(daily_loss_limit=500.0, daily_profit_target=1000.0)
    assert allowed is True
    assert "₹200.00" in msg


def test_auto_sell_stop_loss_hit():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert len(engine.get_open_positions()) == 1

    # Price drops to 94 which is <= stop_loss 95
    results = engine.auto_sell_stop_losses({"RELIANCE.NS": 94.0})
    assert len(results) == 1
    assert results[0]["success"] is True
    assert len(engine.get_open_positions()) == 0


def test_auto_sell_stop_loss_not_triggered():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)

    # Price at 96 which is > stop_loss 95
    results = engine.auto_sell_stop_losses({"RELIANCE.NS": 96.0})
    assert len(results) == 0
    assert len(engine.get_open_positions()) == 1


def test_realized_gains_preserved_across_price_update():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)

    # Sell at profit to create realized_gains
    engine.sell_position("RELIANCE.NS", price=110.0)
    realized_before = engine.portfolio.get("realized_gains", 0)

    # Now open a new position and update prices (should not wipe realized_gains)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("IDEA.NS", 15.0, 14.0)
    engine.update_position_prices({"IDEA.NS": 16.0})

    realized_after = engine.portfolio.get("realized_gains", 0)
    assert realized_after == realized_before, f"Realized gains changed from {realized_before} to {realized_after}"


def test_trade_journaling_notes_on_buy():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0, notes="Bullish breakout on volume")
    assert ok is True
    trades = engine.get_trade_history()
    assert len(trades) == 1
    assert trades[0]["notes"] == "Bullish breakout on volume"


def test_trade_journaling_notes_on_sell():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    engine.sell_position("RELIANCE.NS", price=110.0, notes="Target reached")
    trades = engine.get_trade_history()
    sell_trades = [t for t in trades if t["type"] == "SELL"]
    assert len(sell_trades) == 1
    assert sell_trades[0]["notes"] == "Target reached"


def test_update_trade_notes():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)

    ok, msg = engine.update_trade_notes(0, "Updated thesis: momentum fading")
    assert ok is True
    assert engine.trades[0]["notes"] == "Updated thesis: momentum fading"

    # Invalid index
    ok, msg = engine.update_trade_notes(999, "test")
    assert ok is False


def test_trailing_stop_auto_update():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    from unittest.mock import patch
    import pandas as pd

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 10000.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    initial_trailing = engine.get_open_positions()["RELIANCE.NS"]["trailing_stop"]

    # Mock fetch_ohlcv to return a df with sufficient data and low ATR
    mock_df = pd.DataFrame({
        "Open": [100.0] * 30,
        "High": [101.0] * 30,
        "Low": [99.0] * 30,
        "Close": [100.0] * 30,
        "Volume": [1000] * 30
    })
    mock_df.index = pd.date_range("2026-01-01", periods=30, freq="h")

    with patch("core.market_data.fetch_ohlcv", return_value=mock_df):
        # Price rises to 110, trailing should move up
        current_prices = {"RELIANCE.NS": 110.0}
        updates = engine.update_trailing_stops(current_prices, atr_multiplier=2.0)
        assert len(updates) == 1
        assert updates[0]["new_stop"] > initial_trailing, f"Trailing stop should move up, was {initial_trailing}, now {updates[0]['new_stop']}"
        first_stop = updates[0]["new_stop"]

        # Price drops, trailing should NOT move down
        current_prices = {"RELIANCE.NS": 105.0}
        engine.update_trailing_stops(current_prices, atr_multiplier=2.0)
        pos = engine.get_open_positions()["RELIANCE.NS"]
        assert pos["trailing_stop"] == first_stop, f"Trailing stop should not move down from {first_stop}"


def test_export_trades_csv():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0, notes="Test trade")

    csv_data = engine.export_trades_csv()
    assert "RELIANCE.NS" in csv_data
    assert "Test trade" in csv_data
    assert "BUY" in csv_data
    assert "type,symbol,quantity,price" in csv_data


def test_export_positions_csv():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)

    csv_data = engine.export_positions_csv()
    assert "RELIANCE.NS" in csv_data
    assert "100.0" in csv_data
    assert "symbol,quantity,entry_price" in csv_data


def test_auto_sell_stop_loss_includes_trailing_stop():
    data_dir = Path("data")
    for f in ["portfolio.json", "trades.json"]:
        p = data_dir / f
        if p.exists():
            p.unlink()

    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)

    # Manually set trailing stop higher than stop loss
    engine.get_open_positions()["RELIANCE.NS"]["trailing_stop"] = 98.0

    # Price drops to 97 which is <= trailing_stop 98 but > stop_loss 95
    results = engine.auto_sell_stop_losses({"RELIANCE.NS": 97.0})
    assert len(results) == 1
    assert results[0]["exit_type"] == "trailing_stop"
    assert len(engine.get_open_positions()) == 0
