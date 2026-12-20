"""Tests for core.indicators."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import numpy as np
from core.indicators import (
    calculate_rsi, calculate_ema, calculate_macd,
    calculate_atr, calculate_support_resistance, calculate_volume_ma
)


def make_series(n=100, base=100.0, drift=0.5):
    idx = pd.date_range("2026-01-01", periods=n, freq="D")
    close = base + np.arange(n) * drift
    return pd.Series(close, index=idx, name="Close")


def test_rsi_overbought():
    # Rising prices -> high RSI
    prices = make_series(n=60)
    rsi = calculate_rsi(prices, period=14)
    assert rsi.iloc[-1] > 70


def test_rsi_oversold():
    # Falling prices -> low RSI
    prices = make_series(n=60, base=500.0, drift=-5.0)
    rsi = calculate_rsi(prices, period=14)
    assert rsi.iloc[-1] < 30


def test_rsi_neutral_range():
    prices = make_series(n=60, base=100.0, drift=0.1)
    rsi = calculate_rsi(prices, period=14)
    last = rsi.iloc[-1]
    assert 0 <= last <= 100


def test_ema_uses_ewm():
    prices = make_series(n=60, base=100.0, drift=1.0)
    ema = calculate_ema(prices, 20)
    # EMA of trending series should be above first values, below last
    assert ema.iloc[-1] > ema.iloc[0]


def test_macd():
    prices = make_series(n=120)
    macd, macd_signal, macd_hist = calculate_macd(prices, fast=12, slow=26, signal=9)
    assert len(macd) == len(prices)
    assert len(macd_signal) == len(prices)
    assert len(macd_hist) == len(prices)
    # macd_hist is macd - signal
    pd.testing.assert_series_equal(macd_hist, macd - macd_signal, check_names=False)


def test_atr_positive():
    idx = pd.date_range("2026-01-01", periods=60, freq="D")
    close = pd.Series(np.linspace(100, 110, 60), index=idx)
    high = close + pd.Series(np.random.default_rng(0).uniform(0.5, 2, 60), index=idx)
    low = close - pd.Series(np.random.default_rng(1).uniform(0.5, 2, 60), index=idx)
    atr = calculate_atr(high, low, close, period=14)
    # ATR should be positive
    assert (atr.dropna() > 0).all()


def test_support_resistance():
    idx = pd.date_range("2026-01-01", periods=60, freq="D")
    close = pd.Series(np.linspace(100, 110, 60), index=idx)
    high = close + 1.0
    low = close - 1.0
    df = pd.DataFrame({"Open": close, "High": high, "Low": low, "Close": close, "Volume": np.ones(60)})
    support, resistance = calculate_support_resistance(df, lookback=20)
    assert support > 0
    assert resistance > support


def test_volume_ma():
    idx = pd.date_range("2026-01-01", periods=60, freq="D")
    volume = pd.Series(np.ones(60) * 10, index=idx)
    ma = calculate_volume_ma(volume, period=20)
    # first 19 values are NaN, then valid
    assert ma.iloc[19] == 10
    assert pd.isna(ma.iloc[0])
