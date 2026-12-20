import yfinance as yf
import pandas as pd
import json
from pathlib import Path
from datetime import datetime, timedelta
from config import IST, MARKET_CACHE_DIR

def is_market_open():
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return False
    open_time = now.replace(hour=9, minute=15, second=0, microsecond=0)
    close_time = now.replace(hour=15, minute=30, second=0, microsecond=0)
    return open_time <= now <= close_time

def get_market_status():
    return "OPEN" if is_market_open() else "CLOSED"

def _cache_path(symbol):
    return MARKET_CACHE_DIR / f"{symbol}.json"

def _load_cache(symbol, max_age_minutes=60):
    path = _cache_path(symbol)
    if not path.exists():
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            cache = json.load(f)
        cached_at = datetime.fromisoformat(cache.get("fetched_at", "2000-01-01"))
        if cached_at.tzinfo is None:
            cached_at = cached_at.replace(tzinfo=IST)
        if datetime.now(IST) - cached_at > timedelta(minutes=max_age_minutes):
            return None
        df = pd.DataFrame(cache["data"])
        if not df.empty and 'Datetime' in df.columns:
            df['Datetime'] = pd.to_datetime(df['Datetime'])
            df.set_index('Datetime', inplace=True)
        return df
    except Exception:
        return None

def _save_cache(symbol, df):
    path = _cache_path(symbol)
    try:
        df_copy = df.copy()
        df_copy.index = df_copy.index.astype(str)
        cache = {
            "symbol": symbol,
            "fetched_at": datetime.now(IST).isoformat(),
            "data": df_copy.reset_index().to_dict(orient="records")
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(cache, f, default=str)
    except Exception:
        pass

def fetch_ohlcv(symbol, period="1mo", interval="1h", use_cache=True):
    if use_cache:
        cached = _load_cache(symbol, max_age_minutes=30)
        if cached is not None and not cached.empty:
            return cached
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)
        if df is None or df.empty:
            return None
        df = df.dropna()
        if df.index.tz is None:
            df.index = df.index.tz_localize(IST)
        else:
            df.index = df.index.tz_convert(IST)
        if use_cache:
            _save_cache(symbol, df)
        return df
    except Exception as e:
        cached = _load_cache(symbol, max_age_minutes=1440)
        if cached is not None and not cached.empty:
            return cached
        return None

def fetch_daily_history(symbol, period="6mo"):
    """Fetch daily historical data for backtesting."""
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval="1d")
        if df is None or df.empty:
            return None
        df = df.dropna()
        if df.index.tz is None:
            df.index = df.index.tz_localize(IST)
        else:
            df.index = df.index.tz_convert(IST)
        return df
    except Exception:
        return None

def get_current_price(symbol):
    df = fetch_ohlcv(symbol, period="5d", interval="1d", use_cache=True)
    if df is not None and not df.empty:
        return float(df['Close'].iloc[-1])
    return None