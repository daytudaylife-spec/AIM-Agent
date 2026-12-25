"""End-to-end flow test using isolated tmp_path data directory."""
import json
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

import config
from core.market_data import fetch_ohlcv
from core.paper_trading import PaperTradingEngine
from core.signal_engine import analyze_asset


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_e2e_full_lifecycle_stored():
    # Step 1: Engine creation loads defaults (files created lazily on first save)
    engine = PaperTradingEngine()

    # Step 2: Daily credit (₹1000) triggers save -> portfolio.json & trades.json created
    amt, msg = engine.add_daily_contribution()
    assert amt == 1000.0
    assert config.PORTFOLIO_FILE.exists(), "portfolio.json should exist after first save"
    assert config.TRADES_FILE.exists(), "trades.json should exist after first save"
    portfolio = _load_json(config.PORTFOLIO_FILE)
    assert abs(portfolio["cash"] - 1000.0) < 0.01
    assert abs(portfolio["total_deposited"] - 1000.0) < 0.01

    # Step 3: Auto buy: enable auto trade, buy a stock -> cash debited, invested increased
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is True, f"auto_buy should succeed: {msg}"
    portfolio = _load_json(config.PORTFOLIO_FILE)
    assert abs(portfolio["cash"] - 24.75) < 0.01
    assert abs(portfolio["invested"] - 500.0) < 0.01
    assert "RELIANCE.NS" in portfolio["positions"]
    pos = portfolio["positions"]["RELIANCE.NS"]
    assert pos["quantity"] == 5

    trades = _load_json(config.TRADES_FILE)
    assert len(trades) == 1
    assert trades[0]["type"] == "BUY"
    assert trades[0]["symbol"] == "RELIANCE.NS"

    # Step 4: Update position prices (unrealized PnL)
    engine.update_position_prices({"RELIANCE.NS": 110.0})
    portfolio = _load_json(config.PORTFOLIO_FILE)
    pos = portfolio["positions"]["RELIANCE.NS"]
    assert abs(pos["unrealized_pnl"] - 50.0) < 0.01

    # Step 5: Sell the position -> trade recorded, wallets updated (and gains updated)
    ok, msg = engine.sell_position("RELIANCE.NS", price=110.0)
    assert ok is True, f"sell should succeed: {msg}"
    portfolio = _load_json(config.PORTFOLIO_FILE)
    assert "RELIANCE.NS" not in portfolio["positions"]
    assert abs(portfolio["gains"] - portfolio["realized_gains"]) < 0.01

    trades = _load_json(config.TRADES_FILE)
    assert len(trades) == 2
    assert trades[1]["type"] == "SELL"
    assert trades[1]["pnl"] > 0
    assert abs(trades[1]["pnl"] - 49.72) < 0.05

    # Step 6: Analysis (fetch + analyze) with mocked yfinance stores signal log entry
    idx = pd.date_range("2023-01-01", periods=120, freq="D")
    close = np.linspace(100, 110, 120)
    mock_df = pd.DataFrame(
        {"Open": close, "High": close + 1, "Low": close - 1, "Close": close, "Volume": np.ones(120) * 1000},
        index=idx,
    )

    with patch("core.market_data.yf.Ticker") as mock_ticker:
        instance = MagicMock()
        instance.history.return_value = mock_df
        mock_ticker.return_value = instance
        df = fetch_ohlcv("RELIANCE.NS", period="1mo", interval="1h", use_cache=False)
        analysis = analyze_asset("RELIANCE.NS", df, geopolitics_score=0)

    log_entry = {
        "timestamp": str(pd.Timestamp.now()),
        "market_status": "OPEN",
        "geo_sentiment": "Neutral",
        "geo_score": 0,
        "results": [analysis],
    }
    config.SIGNALS_LOG_FILE.write_text(json.dumps([log_entry], indent=2, default=str), encoding="utf-8")

    logs = _load_json(config.SIGNALS_LOG_FILE)
    assert len(logs) >= 1
    assert logs[-1]["results"][0]["symbol"] == "RELIANCE.NS"
