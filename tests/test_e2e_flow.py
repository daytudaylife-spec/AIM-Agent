"""End-to-end flow test: verifies the complete lifecycle is stored in JSON data stores."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock

from core.paper_trading import PaperTradingEngine
from core.market_data import fetch_ohlcv
from core.signal_engine import analyze_asset
from config import (
    WATCHLIST_FILE, PORTFOLIO_FILE, TRADES_FILE,
    SIGNALS_LOG_FILE, GEOPOLITICS_FILE
)


def _reset_data_files():
    """Remove data JSON files so the flow starts clean."""
    for f in [
        WATCHLIST_FILE, PORTFOLIO_FILE, TRADES_FILE,
        SIGNALS_LOG_FILE, GEOPOLITICS_FILE, Path("data/backtest.json"),
    ]:
        if f.exists():
            f.unlink()
    cache_dir = Path("data/market_cache")
    if cache_dir.exists():
        for f in cache_dir.glob("*.json"):
            f.unlink()


def _load_json(path, default):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_e2e_full_lifecycle_stored():
    _reset_data_files()

    # Step 1: Engine creation loads defaults (files created lazily on first save)
    engine = PaperTradingEngine()

    # Step 2: Daily credit (₹1000) triggers save -> portfolio.json & trades.json created
    amt, msg = engine.add_daily_contribution()
    assert amt == 1000.0
    assert PORTFOLIO_FILE.exists(), "portfolio.json should exist after first save"
    assert TRADES_FILE.exists(), "trades.json should exist after first save"
    portfolio = _load_json(PORTFOLIO_FILE, {})
    assert abs(portfolio["cash"] - 1000.0) < 0.01, "Daily credit should be in cash"
    assert abs(portfolio["total_deposited"] - 1000.0) < 0.01

    # Step 3: Auto buy: enable auto trade, buy a stock -> cash debited, invested increased
    engine.set_auto_trade(True)
    # set cash so that a buy at price=100 works: debit=300 -> qty=3, cost=300, txn=1.5
    engine.portfolio["cash"] = 500.0
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is True, f"auto_buy should succeed: {msg}"
    portfolio = _load_json(PORTFOLIO_FILE, {})
    # cash = 500 - (300 + 0.15 txn_cost at 0.05%) = 199.85 ; invested = 300
    assert abs(portfolio["cash"] - 199.85) < 0.01, f"cash after debit: {portfolio['cash']}"
    assert abs(portfolio["invested"] - 300.0) < 0.01, "invested should equal cost"
    # Position created
    assert "RELIANCE.NS" in portfolio["positions"], "Position should exist"
    pos = portfolio["positions"]["RELIANCE.NS"]
    assert pos["quantity"] == 3
    # Trade recorded in trades.json
    trades = _load_json(TRADES_FILE, [])
    assert len(trades) == 1, f"Expected 1 trade, got {len(trades)}"
    assert trades[0]["type"] == "BUY"
    assert trades[0]["symbol"] == "RELIANCE.NS"

    # Step 4: Update position prices (unrealized PnL)
    engine.update_position_prices({"RELIANCE.NS": 110.0})
    portfolio = _load_json(PORTFOLIO_FILE, {})
    pos = portfolio["positions"]["RELIANCE.NS"]
    # current value = 3 * 110 = 330 ; invested = 300 -> unrealized = 30
    assert abs(pos["unrealized_pnl"] - 30.0) < 0.01, f"unrealized pnl: {pos['unrealized_pnl']}"

    # Step 5: Sell the position -> trade recorded, wallets updated
    ok, msg = engine.sell_position("RELIANCE.NS", price=110.0)
    assert ok is True, f"sell should succeed: {msg}"
    portfolio = _load_json(PORTFOLIO_FILE, {})
    assert "RELIANCE.NS" not in portfolio["positions"], "Position should be closed"
    trades = _load_json(TRADES_FILE, [])
    assert len(trades) == 2, f"Expected 2 trades, got {len(trades)}"
    assert trades[1]["type"] == "SELL"
    assert trades[1]["symbol"] == "RELIANCE.NS"
    # SELL realized PnL should be positive (~29.83 after 0.17 txn cost on 330 proceeds)
    assert trades[1]["pnl"] > 0
    assert abs(trades[1]["pnl"] - 29.83) < 0.05

    # Step 6: Analysis (fetch + analyze) with mocked yfinance stores signal log entry
    idx = pd.date_range("2023-01-01", periods=120, freq="D")
    close = np.linspace(100, 110, 120)
    mock_df = pd.DataFrame({
        "Open": close, "High": close + 1, "Low": close - 1, "Close": close,
        "Volume": np.ones(120) * 1000
    }, index=idx)

    with patch("core.market_data.yf.Ticker") as mock_ticker:
        instance = MagicMock()
        instance.history.return_value = mock_df
        mock_ticker.return_value = instance
        df = fetch_ohlcv("RELIANCE.NS", period="1mo", interval="1h", use_cache=False)
        analysis = analyze_asset("RELIANCE.NS", df, geopolitics_score=0)

    # Simulate what app.py run_scan_cycle does: append scan entry to signals_log.json
    log_entry = {
        "timestamp": str(pd.Timestamp.now()),
        "market_status": "OPEN",
        "geo_sentiment": "Neutral",
        "geo_score": 0,
        "results": [analysis]
    }
    logs = json.loads(SIGNALS_LOG_FILE.read_text()) if SIGNALS_LOG_FILE.exists() else []
    logs.append(log_entry)
    SIGNALS_LOG_FILE.write_text(json.dumps(logs, indent=2, default=str))

    # Signals log should contain an entry with the scan results
    logs = _load_json(SIGNALS_LOG_FILE, [])
    assert len(logs) >= 1, "signals_log.json should have entries after a scan"
    entry = logs[-1]
    assert "results" in entry
    assert entry["results"][0]["symbol"] == "RELIANCE.NS"
    assert entry["market_status"] in ("OPEN", "CLOSED")
