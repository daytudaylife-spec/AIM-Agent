"""Tests for core.signal_engine."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import numpy as np
from core.signal_engine import analyze_asset


def make_trend_df(trend="up", n=100):
    idx = pd.date_range("2026-01-01", periods=n, freq="h")
    if trend == "up":
        close = np.linspace(100, 200, n)   # uptrend: EMA20 > EMA50, RSI oversold-ish
        high = close + 5
        low = close - 5
    elif trend == "down":
        close = np.linspace(200, 100, n)   # downtrend
        high = close + 5
        low = close - 5
    else:  # neutral / oscillating
        close = 150 + np.sin(np.arange(n) / 10) * 10
        high = close + 5
        low = close - 5

    df = pd.DataFrame({
        "Open": close,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": np.ones(n)
    }, index=idx)
    return df


def test_analyze_asset_insufficient_data():
    result = analyze_asset("TEST.NS", None)
    assert result["signal"] == "DATA UNAVAILABLE"
    assert "Insufficient" in result["reasons"][0]
    assert result["price"] is None


def test_analyze_asset_empty_df():
    result = analyze_asset("TEST.NS", pd.DataFrame())
    assert result["signal"] == "DATA UNAVAILABLE"


def test_analyze_asset_short_df():
    small = make_trend_df("up", n=10)
    result = analyze_asset("TEST.NS", small)
    assert result["signal"] == "DATA UNAVAILABLE"


def test_analyze_asset_buy_candidate_uptrend():
    df = make_trend_df("up", n=100)
    result = analyze_asset("RELIANCE.NS", df, geopolitics_score=0)
    assert result["symbol"] == "RELIANCE.NS"
    assert result["price"] is not None
    assert result["signal"] in ("BUY CANDIDATE", "WATCH", "WAIT")
    assert isinstance(result["score"], int)
    assert result["stop_loss"] is not None


def test_analyze_asset_geopolitics_bullish():
    df = make_trend_df("up", n=100)
    res_neutral = analyze_asset("RELIANCE.NS", df, geopolitics_score=0)
    res_bullish = analyze_asset("RELIANCE.NS", df, geopolitics_score=5)
    # Bullish geopolitics should not lower score vs neutral for an up-trending asset
    assert res_bullish["score"] >= res_neutral["score"]


def test_analyze_asset_geopolitics_bearish():
    df = make_trend_df("down", n=100)
    res_neutral = analyze_asset("RELIANCE.NS", df, geopolitics_score=0)
    res_bearish = analyze_asset("RELIANCE.NS", df, geopolitics_score=-5)
    # Bearish geopolitics should not raise score vs neutral
    assert res_bearish["score"] <= res_neutral["score"]


def test_analyze_asset_signal_classification():
    # High score -> BUY CANDIDATE
    df_up = make_trend_df("up", n=100)
    res_up = analyze_asset("RELIANCE.NS", df_up, geopolitics_score=10)
    assert res_up["signal"] in ("BUY CANDIDATE", "WATCH")

    # Very low score -> EXIT REVIEW possible
    df_down = make_trend_df("down", n=100)
    res_down = analyze_asset("RELIANCE.NS", df_down, geopolitics_score=-10)
    assert res_down["signal"] in ("EXIT REVIEW", "WAIT")


def test_stop_loss_below_price():
    df = make_trend_df("up", n=100)
    result = analyze_asset("RELIANCE.NS", df, geopolitics_score=0)
    if result["stop_loss"] is not None and result["price"] is not None:
        assert result["stop_loss"] <= result["price"]
