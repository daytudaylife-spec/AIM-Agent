import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

import config
from config import IST, MARKET_CACHE_DIR
from core.app_helpers import load_json, save_json


def get_nse_holiday_name(now=None):
    """Return holiday name if *now* falls on a configured NSE holiday, else None."""
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)
    return config.NSE_HOLIDAYS.get(now.strftime("%Y-%m-%d"))


def is_market_open(now=None):
    """Return True when NSE cash market hours are open (Mon-Fri 09:15-15:30 IST, non-holiday)."""
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)
    if now.weekday() >= 5:
        return False
    if get_nse_holiday_name(now=now):
        return False
    open_time = now.replace(hour=9, minute=15, second=0, microsecond=0)
    close_time = now.replace(hour=15, minute=30, second=0, microsecond=0)
    return open_time <= now <= close_time


def get_market_status(now=None):
    return "OPEN" if is_market_open(now=now) else "CLOSED"


def get_market_status_detail(now=None):
    """Human-readable market status including NSE holiday reason when applicable."""
    now = now or datetime.now(IST)
    if is_market_open(now=now):
        return "OPEN"
    holiday = get_nse_holiday_name(now=now)
    if holiday:
        return f"CLOSED ({holiday})"
    if now.astimezone(IST).weekday() >= 5 if now.tzinfo else now.weekday() >= 5:
        return "CLOSED (Weekend)"
    return "CLOSED"


def get_next_nse_open(now=None):
    """Return the next NSE session open datetime (09:15 IST, skipping weekends & holidays)."""
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)

    today_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    if now.weekday() < 5 and not get_nse_holiday_name(now=now) and now < today_open:
        return today_open

    candidate = today_open + timedelta(days=1)
    for _ in range(14):
        if candidate.weekday() < 5 and not get_nse_holiday_name(now=candidate):
            return candidate
        candidate += timedelta(days=1)
    return candidate


def is_nse_eod_window(now=None):
    """Return True during the NSE pre-close profit-lock window (Mon-Fri 15:05-15:28 IST, non-holiday)."""
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)
    if now.weekday() >= 5 or get_nse_holiday_name(now=now):
        return False
    start = now.replace(hour=15, minute=5, second=0, microsecond=0)
    end = now.replace(hour=15, minute=28, second=0, microsecond=0)
    return start <= now <= end


def get_symbol_market(symbol: str) -> str:
    """Classify a yfinance symbol into CRYPTO, NSE, or US."""
    sym = (symbol or "").upper().strip()
    if sym.endswith("-USD") or sym.endswith("-INR") or sym.endswith("-USDT"):
        return "CRYPTO"
    if sym.endswith(".NS") or sym.endswith(".BO"):
        return "NSE"
    return "US"


def is_symbol_market_open(symbol: str, now=None) -> bool:
    """Check whether the specific market for *symbol* is open in IST."""
    market = get_symbol_market(symbol)
    if market == "CRYPTO":
        return True
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)

    if market == "NSE":
        return is_market_open(now=now)

    # US equities (regular hours ~ 19:00-01:30 EDT / 20:00-02:30 EST in IST)
    # Use broad IST window (19:00-02:30 next day) on Mon-Fri / Sat early morning
    hm = now.hour * 60 + now.minute
    wd = now.weekday()
    if wd < 5 and hm >= 19 * 60:
        return True
    if 1 <= wd <= 5 and hm <= 2 * 60 + 30:
        return True
    return False


def _sanitize_cache_key(part: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(part))


def _cache_path(symbol, period="1mo", interval="1h"):
    safe_sym = _sanitize_cache_key(symbol)
    safe_period = _sanitize_cache_key(period)
    safe_interval = _sanitize_cache_key(interval)
    return MARKET_CACHE_DIR / f"{safe_sym}__{safe_period}__{safe_interval}.json"


def _load_cache(symbol, max_age_minutes=60, period="1mo", interval="1h"):
    path = _cache_path(symbol, period=period, interval=interval)
    if not path.exists():
        return None
    try:
        cache = load_json(path, None)
        if not cache:
            return None
        cached_at = datetime.fromisoformat(cache.get("fetched_at", "2000-01-01"))
        if cached_at.tzinfo is None:
            cached_at = cached_at.replace(tzinfo=IST)
        if datetime.now(IST) - cached_at > timedelta(minutes=max_age_minutes):
            return None
        df = pd.DataFrame(cache["data"])
        if not df.empty:
            time_col = "Datetime" if "Datetime" in df.columns else ("Date" if "Date" in df.columns else None)
            if time_col:
                df[time_col] = pd.to_datetime(df[time_col])
                df = df.set_index(time_col)
        return df
    except Exception:
        return None


def _save_cache(symbol, df, period="1mo", interval="1h"):
    path = _cache_path(symbol, period=period, interval=interval)
    try:
        df_copy = df.copy()
        df_copy.index = df_copy.index.astype(str)
        reset_df = df_copy.reset_index()
        # Normalize index column name so reload works regardless of Date vs Datetime
        first_col = reset_df.columns[0]
        if first_col != "Datetime":
            reset_df = reset_df.rename(columns={first_col: "Datetime"})
        cache = {
            "symbol": symbol,
            "period": period,
            "interval": interval,
            "fetched_at": datetime.now(IST).isoformat(),
            "data": reset_df.to_dict(orient="records"),
        }
        save_json(path, cache)
    except Exception:
        pass


def fetch_ohlcv(symbol, period="1mo", interval="1h", use_cache=True):
    if use_cache:
        cached = _load_cache(symbol, max_age_minutes=30, period=period, interval=interval)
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
            _save_cache(symbol, df, period=period, interval=interval)
        return df
    except Exception:
        cached = _load_cache(symbol, max_age_minutes=4320, period=period, interval=interval)
        if cached is not None and not cached.empty:
            return cached
        return None


def fetch_daily_history(symbol, period="6mo", interval="1d", use_cache=True):
    """Fetch historical data for backtesting (cached by symbol+period+interval)."""
    if use_cache:
        cached = _load_cache(symbol, max_age_minutes=60, period=period, interval=interval)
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
            _save_cache(symbol, df, period=period, interval=interval)
        return df
    except Exception:
        cached = _load_cache(symbol, max_age_minutes=4320, period=period, interval=interval)
        if cached is not None and not cached.empty:
            return cached
        return None


def get_current_price(symbol):
    df = fetch_ohlcv(symbol, period="5d", interval="1d", use_cache=True)
    if df is not None and not df.empty:
        return float(df["Close"].iloc[-1])
    return None


def fetch_ohlcv_parallel(symbols, period="1mo", interval="1h", use_cache=True, max_workers=8):
    """Fetch OHLCV concurrently for a list of symbols while preserving per-symbol cache."""
    unique_symbols = list(dict.fromkeys(s for s in symbols if s))
    results = {}
    if not unique_symbols:
        return results
    workers = min(max_workers, len(unique_symbols))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(fetch_ohlcv, sym, period, interval, use_cache): sym
            for sym in unique_symbols
        }
        for fut in as_completed(future_map):
            sym = future_map[fut]
            try:
                results[sym] = fut.result()
            except Exception:
                results[sym] = None
    return results
