"""Tests for config module."""
import os
import sys
from pathlib import Path

# Ensure the project root is on sys.path when running from tests dir
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import (
    IST, DEFAULT_WATCHLIST, DAILY_CONTRIBUTION_DEFAULT,
    AUTO_DEBIT_PER_STOCK, MAX_RISK_PER_TRADE_PERCENT,
    MAX_PORTFOLIO_EXPOSURE_PERCENT, STOP_LOSS_ATR_MULTIPLIER,
    TRANSACTION_COST_PERCENT, SCAN_INTERVAL_MINUTES,
    GEOPOLITICS_SENTIMENT_DEFAULT, GEOPOLITICS_REFRESH_MINUTES,
    AUTO_TRADE_ENABLED_DEFAULT,
    WATCHLIST_FILE, PORTFOLIO_FILE, TRADES_FILE, RECIPIENTS_FILE,
    SETTINGS_FILE, SIGNALS_LOG_FILE, GEOPOLITICS_FILE, BACKTEST_FILE,
    MARKET_CACHE_DIR, DATA_DIR, TELEGRAM_BOT_TOKEN
)


def test_default_watchlist_entries():
    assert len(DEFAULT_WATCHLIST) > 0
    for item in DEFAULT_WATCHLIST:
        assert "symbol" in item
        assert "name" in item
        assert "category" in item


def test_default_values():
    assert DAILY_CONTRIBUTION_DEFAULT == 1000.0
    assert AUTO_DEBIT_PER_STOCK == 500.0
    assert MAX_RISK_PER_TRADE_PERCENT == 0.5
    assert MAX_PORTFOLIO_EXPOSURE_PERCENT == 20.0
    assert STOP_LOSS_ATR_MULTIPLIER == 2.0
    assert TRANSACTION_COST_PERCENT == 0.05
    assert SCAN_INTERVAL_MINUTES == 60
    assert GEOPOLITICS_SENTIMENT_DEFAULT in ("Bullish", "Bearish", "Neutral")
    assert GEOPOLITICS_REFRESH_MINUTES == 15
    assert AUTO_TRADE_ENABLED_DEFAULT is False


def test_file_paths_exist():
    assert Path(WATCHLIST_FILE).parent == DATA_DIR
    assert Path(PORTFOLIO_FILE).parent == DATA_DIR
    assert Path(TRADES_FILE).parent == DATA_DIR
    assert Path(RECIPIENTS_FILE).parent == DATA_DIR
    assert Path(SETTINGS_FILE).parent == DATA_DIR
    assert Path(SIGNALS_LOG_FILE).parent == DATA_DIR
    assert Path(GEOPOLITICS_FILE).parent == DATA_DIR
    assert Path(BACKTEST_FILE).parent == DATA_DIR
    assert Path(MARKET_CACHE_DIR).parent == DATA_DIR


def test_data_dir_created():
    assert DATA_DIR.is_dir()
    assert MARKET_CACHE_DIR.is_dir()


def test_telegram_token_default_empty(monkeypatch):
    # TELEGRAM_BOT_TOKEN should be a string
    assert isinstance(TELEGRAM_BOT_TOKEN, str)
