import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

import streamlit as st

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

MARKET_CACHE_DIR = DATA_DIR / "market_cache"
MARKET_CACHE_DIR.mkdir(parents=True, exist_ok=True)

IST = ZoneInfo("Asia/Kolkata")


def _get_secret(key, default=""):
    """Read secret from Streamlit Cloud secrets first, then fall back to .env."""
    try:
        val = st.secrets[key]
        if val and str(val).strip():
            return str(val).strip()
    except Exception:
        pass
    return os.getenv(key, default)

# ---------------------------------------------------------------------------
# 📋 Default watchlist – used when no watchlist file exists yet.
# ---------------------------------------------------------------------------
DEFAULT_WATCHLIST = [
    {"symbol": "RELIANCE.NS", "name": "Reliance Industries", "category": "Large Cap"},
    {"symbol": "TCS.NS", "name": "Tata Consultancy Services", "category": "Large Cap"},
    {"symbol": "HDFCBANK.NS", "name": "HDFC Bank", "category": "Large Cap"},
    {"symbol": "INFY.NS", "name": "Infosys", "category": "Large Cap"},
    {"symbol": "ICICIBANK.NS", "name": "ICICI Bank", "category": "Large Cap"},
    {"symbol": "SBIN.NS", "name": "State Bank of India", "category": "Large Cap"},
    {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel", "category": "Large Cap"},
    {"symbol": "NIFTYBEES.NS", "name": "Nippon India ETF Nifty BeES", "category": "ETF"},
    {"symbol": "BANKBEES.NS", "name": "Nippon India ETF Bank BeES", "category": "ETF"},
    {"symbol": "JUNIORBEES.NS", "name": "Nippon India ETF Nifty Junior BeES", "category": "ETF"},
    {"symbol": "GOLDBEES.NS", "name": "Nippon India ETF Gold BeES", "category": "Gold ETF"},
    {"symbol": "HDFCGOLD.NS", "name": "HDFC Gold ETF", "category": "Gold ETF"},
    {"symbol": "SUZLON.NS", "name": "Suzlon Energy", "category": "Penny/Small Cap"},
    {"symbol": "IDEA.NS", "name": "Vodafone Idea", "category": "Penny/Small Cap"},
    {"symbol": "RVNL.NS", "name": "Rail Vikas Nigam", "category": "Penny/Small Cap"},
    {"symbol": "YESBANK.NS", "name": "Yes Bank", "category": "Penny/Small Cap"},
    {"symbol": "GMRINFRA.NS", "name": "GMR Infrastructure", "category": "Penny/Small Cap"},
]

# ---------------------------------------------------------------------------
# 🔐 Sensitive / integration secrets – must come from .env / environment.
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = _get_secret("TELEGRAM_BOT_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# ⚙️ Configuration – environment-variable overridable.
#    If the env var is unset the loader falls back to ``data/settings.json``,
#    then to the hardcoded default below.
# ---------------------------------------------------------------------------

# Daily credit to Cash Wallet (₹ per day)
DAILY_CONTRIBUTION_DEFAULT = float(os.getenv(
    "AIM_DAILY_CONTRIBUTION", "1000.0"
))

# Max auto-debit per stock purchase (₹)
AUTO_DEBIT_PER_STOCK = float(os.getenv(
    "AIM_AUTO_DEBIT_PER_STOCK", "500.0"
))

# Max risk per trade as portfolio percentage
MAX_RISK_PER_TRADE_PERCENT = float(os.getenv(
    "AIM_MAX_RISK_PER_TRADE_PERCENT", "0.5"
))

# Max portfolio exposure per position as percentage
MAX_PORTFOLIO_EXPOSURE_PERCENT = float(os.getenv(
    "AIM_MAX_PORTFOLIO_EXPOSURE_PERCENT", "20.0"
))

# ATR stop-loss multiplier
STOP_LOSS_ATR_MULTIPLIER = float(os.getenv(
    "AIM_STOP_LOSS_ATR_MULTIPLIER", "2.0"
))

# Transaction cost percent per trade
TRANSACTION_COST_PERCENT = float(os.getenv(
    "AIM_TRANSACTION_COST_PERCENT", "0.05"
))

# Scan interval in minutes
SCAN_INTERVAL_MINUTES = int(os.getenv(
    "AIM_SCAN_INTERVAL_MINUTES", "60"
))

# Default geopolitics sentiment when no RSS refresh has occurred yet
GEOPOLITICS_SENTIMENT_DEFAULT = os.getenv(
    "AIM_GEOPOLITICS_SENTIMENT", "Neutral"
)  # Bullish / Bearish / Neutral

# Geopolitics refresh interval in minutes
GEOPOLITICS_REFRESH_MINUTES = int(os.getenv(
    "AIM_GEOPOLITICS_REFRESH_MINUTES", "15"
))

# Auto-trade safety: off by default
AUTO_TRADE_ENABLED_DEFAULT = os.getenv(
    "AIM_AUTO_TRADE_ENABLED", "false"
).strip().lower() in {"1", "true", "yes", "y"}

# Auto-sell stop-loss: on by default (downside protection)
AUTO_SELL_STOP_LOSS_DEFAULT = os.getenv(
    "AIM_AUTO_SELL_STOP_LOSS", "true"
).strip().lower() in {"1", "true", "yes", "y"}

# Daily loss limit (₹) - pauses auto-trade for the day if hit
DAILY_LOSS_LIMIT_DEFAULT = float(os.getenv(
    "AIM_DAILY_LOSS_LIMIT", "500.0"
))

# Daily profit target (₹) - pauses auto-trade for the day if hit
DAILY_PROFIT_TARGET_DEFAULT = float(os.getenv(
    "AIM_DAILY_PROFIT_TARGET", "1000.0"
))

# Allow fractional paper quantities when price > auto_debit (e.g., TCS, RELIANCE, BTC-USD)
ALLOW_FRACTIONAL_PAPER_DEFAULT = os.getenv(
    "AIM_ALLOW_FRACTIONAL_PAPER", "true"
).strip().lower() in {"1", "true", "yes", "y"}

# Autonomous scan mode: "active_markets" (NSE/US/Crypto by market hours), "all_24_7", or "nse_only"
SCAN_MODE_DEFAULT = os.getenv("AIM_SCAN_MODE", "active_markets").strip().lower()
if SCAN_MODE_DEFAULT not in {"active_markets", "all_24_7", "nse_only"}:
    SCAN_MODE_DEFAULT = "active_markets"

# Require backtest validation before enabling auto-trade
REQUIRE_BACKTEST_VALIDATION_DEFAULT = os.getenv(
    "AIM_REQUIRE_BACKTEST_VALIDATION", "true"
).strip().lower() in {"1", "true", "yes", "y"}

# Autonomous full-market discovery & watchlist curation
AUTONOMOUS_MARKET_DISCOVERY_DEFAULT = os.getenv(
    "AIM_AUTO_MARKET_DISCOVERY", "true"
).strip().lower() in {"1", "true", "yes", "y"}

AUTO_WATCHLIST_SYNC_DEFAULT = os.getenv(
    "AIM_AUTO_WATCHLIST_SYNC", "true"
).strip().lower() in {"1", "true", "yes", "y"}

MAX_WATCHLIST_SIZE_DEFAULT = int(os.getenv(
    "AIM_MAX_WATCHLIST_SIZE", "35"
))

# Autonomous profit-taking & EOD profit-lock controls
AUTO_TAKE_PROFIT_DEFAULT = os.getenv(
    "AIM_AUTO_TAKE_PROFIT", "true"
).strip().lower() in {"1", "true", "yes", "y"}

TAKE_PROFIT_PERCENT_DEFAULT = float(os.getenv(
    "AIM_TAKE_PROFIT_PERCENT", "3.0"
))

AUTO_SIGNAL_EXIT_DEFAULT = os.getenv(
    "AIM_AUTO_SIGNAL_EXIT", "true"
).strip().lower() in {"1", "true", "yes", "y"}

EOD_PROFIT_LOCK_DEFAULT = os.getenv(
    "AIM_EOD_PROFIT_LOCK", "true"
).strip().lower() in {"1", "true", "yes", "y"}

PARTIAL_PROFIT_BOOKING_DEFAULT = os.getenv(
    "AIM_PARTIAL_PROFIT_BOOKING", "true"
).strip().lower() in {"1", "true", "yes", "y"}

CONVICTION_SIZING_DEFAULT = os.getenv(
    "AIM_CONVICTION_SIZING", "true"
).strip().lower() in {"1", "true", "yes", "y"}

BACKTEST_VALIDATION_TIMEFRAME_DEFAULT = os.getenv(
    "AIM_BACKTEST_TIMEFRAME", "1h"
).strip().lower()
if BACKTEST_VALIDATION_TIMEFRAME_DEFAULT not in {"1h", "1d"}:
    BACKTEST_VALIDATION_TIMEFRAME_DEFAULT = "1h"

REQUIRE_POSITIVE_BACKTEST_DEFAULT = os.getenv(
    "AIM_REQUIRE_POSITIVE_BACKTEST", "false"
).strip().lower() in {"1", "true", "yes", "y"}

# NSE Exchange Holiday Calendar (YYYY-MM-DD -> Holiday Name)
NSE_HOLIDAYS = {
    "2025-02-26": "Mahashivratri",
    "2025-03-14": "Holi",
    "2025-03-31": "Id-Ul-Fitr",
    "2025-04-10": "Shri Mahavir Jayanti",
    "2025-04-14": "Dr. Baba Saheb Ambedkar Jayanti",
    "2025-04-18": "Good Friday",
    "2025-05-01": "Maharashtra Day",
    "2025-08-15": "Independence Day",
    "2025-08-27": "Ganesh Chaturthi",
    "2025-10-02": "Mahatma Gandhi Jayanti",
    "2025-10-21": "Diwali Laxmi Pujan",
    "2025-10-22": "Balipratipada",
    "2025-11-05": "Prakash Gurpurb",
    "2025-12-25": "Christmas",
    "2026-01-26": "Republic Day",
    "2026-03-03": "Holi",
    "2026-03-26": "Shri Ram Navami",
    "2026-04-03": "Good Friday",
    "2026-04-14": "Dr. Baba Saheb Ambedkar Jayanti",
    "2026-05-01": "Maharashtra Day",
    "2026-08-15": "Independence Day",
    "2026-10-02": "Mahatma Gandhi Jayanti",
    "2026-11-08": "Diwali Laxmi Pujan",
    "2026-12-25": "Christmas",
    "2027-01-26": "Republic Day",
    "2027-05-01": "Maharashtra Day",
    "2027-08-15": "Independence Day",
    "2027-10-02": "Mahatma Gandhi Jayanti",
    "2027-12-25": "Christmas",
}
_EXTRA_HOLIDAYS = os.getenv("AIM_NSE_HOLIDAYS", "").strip()
if _EXTRA_HOLIDAYS:
    for _d in _EXTRA_HOLIDAYS.split(","):
        if _d.strip():
            NSE_HOLIDAYS[_d.strip()] = "Custom Exchange Holiday"

# ---------------------------------------------------------------------------
# 🧠 Adaptive / Learning Layer
# ---------------------------------------------------------------------------
# Enable adaptive auto-tune (ON by OFF default for safety)
ADAPTIVE_ENABLE_DEFAULT = os.getenv(
    "AIM_ADAPTIVE_ENABLE", "false"
).strip().lower() in {"1", "true", "yes", "y"}

# Re-tune interval in days
ADAPTIVE_RETRAIN_DAYS_DEFAULT = int(os.getenv(
    "AIM_ADAPTIVE_RETRAIN_DAYS", "30"
))

# Minimum number of live trades before a tuned param set is trusted
ADAPTIVE_MIN_TRADES_DEFAULT = int(os.getenv(
    "AIM_ADAPTIVE_MIN_TRADES", "10"
))

# Expectancy‑score weights (tune these if you adjust the auto‑tune logic)
ADAPTIVE_SCORE_WIN_DEFAULT = float(os.getenv(
    "AIM_ADAPTIVE_SCORE_WIN", "1.0"
))
ADAPTIVE_SCORE_RETURN_DEFAULT = float(os.getenv(
    "AIM_ADAPTIVE_SCORE_RETURN", "1.0"
))
ADAPTIVE_SCORE_DD_DEFAULT = float(os.getenv(
    "AIM_ADAPTIVE_SCORE_DD", "-0.5"
))

# ---------------------------------------------------------------------------
# 📦 Segmented symbol lists for full-market scan
# ---------------------------------------------------------------------------
SEGMENT_SYMBOLS = {
    "Stocks": [
        {"symbol": "RELIANCE.NS", "name": "Reliance Industries", "category": "Large Cap"},
        {"symbol": "TCS.NS", "name": "Tata Consultancy Services", "category": "Large Cap"},
        {"symbol": "HDFCBANK.NS", "name": "HDFC Bank", "category": "Large Cap"},
        {"symbol": "INFY.NS", "name": "Infosys", "category": "Large Cap"},
        {"symbol": "ICICIBANK.NS", "name": "ICICI Bank", "category": "Large Cap"},
        {"symbol": "SBIN.NS", "name": "State Bank of India", "category": "Large Cap"},
        {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel", "category": "Large Cap"},
        {"symbol": "ITC.NS", "name": "ITC Limited", "category": "Large Cap"},
        {"symbol": "KOTAKBANK.NS", "name": "Kotak Mahindra Bank", "category": "Large Cap"},
        {"symbol": "BHEL.NS", "name": "BHEL", "category": "Large Cap"},
        {"symbol": "ULTRACEMCO.NS", "name": "Ultra Cement", "category": "Large Cap"},
        {"symbol": "TITAN.NS", "name": "Titan Company", "category": "Large Cap"},
        {"symbol": "ONGC.NS", "name": "Oil Gas Corp", "category": "Large Cap"},
        {"symbol": "LTIM.NS", "name": "Larsen & Toubro", "category": "Large Cap"},
        {"symbol": "CIPLA.NS", "name": "Cipla", "category": "Large Cap"},
    ],
    "ETF": [
        {"symbol": "NIFTYBEES.NS", "name": "Nippon India ETF Nifty BeES", "category": "ETF"},
        {"symbol": "BANKBEES.NS", "name": "Nippon India ETF Bank BeES", "category": "ETF"},
        {"symbol": "JUNIORBEES.NS", "name": "Nippon India ETF Nifty Junior BeES", "category": "ETF"},
        {"symbol": "SETF.NS", "name": "ICICI Bank Nifty 50 ETF", "category": "ETF"},
        {"symbol": "BEES.NS", "name": "Aditya Birla Sun Life Nifty BeES", "category": "ETF"},
    ],
    "Gold": [
        {"symbol": "GOLDBEES.NS", "name": "Nippon India ETF Gold BeES", "category": "Gold ETF"},
        {"symbol": "HDFCGOLD.NS", "name": "HDFC Gold ETF", "category": "Gold ETF"},
        {"symbol": "ICICIGOLD.NS", "name": "ICICI Prudential Gold ETF", "category": "Gold ETF"},
        {"symbol": "KOTAKGOLD.NS", "name": "Kotak Gold ETF", "category": "Gold ETF"},
        {"symbol": "AXISGOLD.NS", "name": "Axis Gold ETF", "category": "Gold ETF"},
    ],
    "Penny Stocks": [
        {"symbol": "SUZLON.NS", "name": "Suzlon Energy", "category": "Penny/Small Cap"},
        {"symbol": "IDEA.NS", "name": "Vodafone Idea", "category": "Penny/Small Cap"},
        {"symbol": "RVNL.NS", "name": "Rail Vikas Nigam", "category": "Penny/Small Cap"},
        {"symbol": "YESBANK.NS", "name": "Yes Bank", "category": "Penny/Small Cap"},
        {"symbol": "GMRINFRA.NS", "name": "GMR Infrastructure", "category": "Penny/Small Cap"},
        {"symbol": "DishTV.NS", "name": "Dish TV India", "category": "Penny/Small Cap"},
        {"symbol": "ESSAROIL.NS", "name": "Essar Oil", "category": "Penny/Small Cap"},
        {"symbol": "ALOKIND.NS", "name": "Alok Industries", "category": "Penny/Small Cap"},
        {"symbol": "JAIPRAKASH.NS", "name": "Jaiprakash Associates", "category": "Penny/Small Cap"},
        {"symbol": "STRIDES.NS", "name": "Strides Pharma", "category": "Penny/Small Cap"},
        {"symbol": "TATATECH.NS", "name": "Tata Technologies", "category": "Penny/Small Cap"},
        {"symbol": "MOTHERSON.NS", "name": "Samvardhana Motherson", "category": "Penny/Small Cap"},
    ],
    "Crypto": [
        {"symbol": "BTC-USD", "name": "Bitcoin", "category": "Cryptocurrency"},
        {"symbol": "ETH-USD", "name": "Ethereum", "category": "Cryptocurrency"},
    ],
    "US Stocks": [
        {"symbol": "AAPL", "name": "Apple Inc.", "category": "US Large Cap"},
        {"symbol": "TSLA", "name": "Tesla Inc.", "category": "US Large Cap"},
        {"symbol": "NVDA", "name": "NVIDIA Corp", "category": "US Large Cap"},
    ],
}

# ---------------------------------------------------------------------------
# 🌐 Complete Multi-Sector Market Discovery Universe (for autonomous scanning)
# ---------------------------------------------------------------------------
MARKET_UNIVERSE = {
    "Banking & Finance": [
        {"symbol": "HDFCBANK.NS", "name": "HDFC Bank", "category": "Banking & Finance"},
        {"symbol": "ICICIBANK.NS", "name": "ICICI Bank", "category": "Banking & Finance"},
        {"symbol": "SBIN.NS", "name": "State Bank of India", "category": "Banking & Finance"},
        {"symbol": "AXISBANK.NS", "name": "Axis Bank", "category": "Banking & Finance"},
        {"symbol": "KOTAKBANK.NS", "name": "Kotak Mahindra Bank", "category": "Banking & Finance"},
        {"symbol": "BAJFINANCE.NS", "name": "Bajaj Finance", "category": "Banking & Finance"},
        {"symbol": "INDUSINDBK.NS", "name": "IndusInd Bank", "category": "Banking & Finance"},
    ],
    "IT & Tech": [
        {"symbol": "TCS.NS", "name": "Tata Consultancy Services", "category": "IT & Tech"},
        {"symbol": "INFY.NS", "name": "Infosys", "category": "IT & Tech"},
        {"symbol": "WIPRO.NS", "name": "Wipro", "category": "IT & Tech"},
        {"symbol": "HCLTECH.NS", "name": "HCL Technologies", "category": "IT & Tech"},
        {"symbol": "TECHM.NS", "name": "Tech Mahindra", "category": "IT & Tech"},
        {"symbol": "LTIM.NS", "name": "LTIMindtree", "category": "IT & Tech"},
    ],
    "Energy & Power": [
        {"symbol": "RELIANCE.NS", "name": "Reliance Industries", "category": "Energy & Power"},
        {"symbol": "ONGC.NS", "name": "Oil & Natural Gas Corp", "category": "Energy & Power"},
        {"symbol": "NTPC.NS", "name": "NTPC", "category": "Energy & Power"},
        {"symbol": "POWERGRID.NS", "name": "Power Grid Corp", "category": "Energy & Power"},
        {"symbol": "COALINDIA.NS", "name": "Coal India", "category": "Energy & Power"},
        {"symbol": "BPCL.NS", "name": "Bharat Petroleum", "category": "Energy & Power"},
        {"symbol": "TATAPOWER.NS", "name": "Tata Power", "category": "Energy & Power"},
    ],
    "Defence & Infra": [
        {"symbol": "HAL.NS", "name": "Hindustan Aeronautics", "category": "Defence & Infra"},
        {"symbol": "BEL.NS", "name": "Bharat Electronics", "category": "Defence & Infra"},
        {"symbol": "LT.NS", "name": "Larsen & Toubro", "category": "Defence & Infra"},
        {"symbol": "ADANIPORTS.NS", "name": "Adani Ports", "category": "Defence & Infra"},
        {"symbol": "BHEL.NS", "name": "BHEL", "category": "Defence & Infra"},
        {"symbol": "ULTRACEMCO.NS", "name": "UltraTech Cement", "category": "Defence & Infra"},
    ],
    "Pharma & Defensive": [
        {"symbol": "SUNPHARMA.NS", "name": "Sun Pharma", "category": "Pharma & Defensive"},
        {"symbol": "CIPLA.NS", "name": "Cipla", "category": "Pharma & Defensive"},
        {"symbol": "DRREDDY.NS", "name": "Dr. Reddy's Labs", "category": "Pharma & Defensive"},
        {"symbol": "DIVISLAB.NS", "name": "Divi's Laboratories", "category": "Pharma & Defensive"},
        {"symbol": "HINDUNILVR.NS", "name": "Hindustan Unilever", "category": "Pharma & Defensive"},
        {"symbol": "ITC.NS", "name": "ITC Limited", "category": "Pharma & Defensive"},
        {"symbol": "NESTLEIND.NS", "name": "Nestle India", "category": "Pharma & Defensive"},
    ],
    "Auto & Metals": [
        {"symbol": "MARUTI.NS", "name": "Maruti Suzuki", "category": "Auto & Metals"},
        {"symbol": "M&M.NS", "name": "Mahindra & Mahindra", "category": "Auto & Metals"},
        {"symbol": "BAJAJ-AUTO.NS", "name": "Bajaj Auto", "category": "Auto & Metals"},
        {"symbol": "EICHERMOT.NS", "name": "Eicher Motors", "category": "Auto & Metals"},
        {"symbol": "TATASTEEL.NS", "name": "Tata Steel", "category": "Auto & Metals"},
        {"symbol": "JSWSTEEL.NS", "name": "JSW Steel", "category": "Auto & Metals"},
        {"symbol": "HINDALCO.NS", "name": "Hindalco Industries", "category": "Auto & Metals"},
        {"symbol": "VEDL.NS", "name": "Vedanta", "category": "Auto & Metals"},
    ],
    "Consumer & Telecom": [
        {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel", "category": "Consumer & Telecom"},
        {"symbol": "TITAN.NS", "name": "Titan Company", "category": "Consumer & Telecom"},
        {"symbol": "TRENT.NS", "name": "Trent Limited", "category": "Consumer & Telecom"},
        {"symbol": "ASIANPAINT.NS", "name": "Asian Paints", "category": "Consumer & Telecom"},
    ],
    "Mid & Small Cap Growth": [
        {"symbol": "SUZLON.NS", "name": "Suzlon Energy", "category": "Penny/Small Cap"},
        {"symbol": "RVNL.NS", "name": "Rail Vikas Nigam", "category": "Penny/Small Cap"},
        {"symbol": "IRFC.NS", "name": "IRFC", "category": "Penny/Small Cap"},
        {"symbol": "NHPC.NS", "name": "NHPC", "category": "Penny/Small Cap"},
        {"symbol": "IDEA.NS", "name": "Vodafone Idea", "category": "Penny/Small Cap"},
        {"symbol": "YESBANK.NS", "name": "Yes Bank", "category": "Penny/Small Cap"},
        {"symbol": "MOTHERSON.NS", "name": "Samvardhana Motherson", "category": "Penny/Small Cap"},
        {"symbol": "GMRAIRPORT.NS", "name": "GMR Airports", "category": "Penny/Small Cap"},
    ],
    "Index ETFs": [
        {"symbol": "NIFTYBEES.NS", "name": "Nippon Nifty 50 BeES", "category": "ETF"},
        {"symbol": "BANKBEES.NS", "name": "Nippon Bank BeES", "category": "ETF"},
        {"symbol": "JUNIORBEES.NS", "name": "Nippon Nifty Next 50 BeES", "category": "ETF"},
        {"symbol": "ITBEES.NS", "name": "Nippon IT BeES", "category": "ETF"},
        {"symbol": "PHARMABEES.NS", "name": "Nippon Pharma BeES", "category": "ETF"},
    ],
    "Gold & Safe Haven": [
        {"symbol": "GOLDBEES.NS", "name": "Nippon Gold BeES", "category": "Gold ETF"},
        {"symbol": "SILVERBEES.NS", "name": "Nippon Silver BeES", "category": "Gold ETF"},
        {"symbol": "HDFCGOLD.NS", "name": "HDFC Gold ETF", "category": "Gold ETF"},
        {"symbol": "ICICIGOLD.NS", "name": "ICICI Prudential Gold ETF", "category": "Gold ETF"},
    ],
    "Crypto": [
        {"symbol": "BTC-USD", "name": "Bitcoin", "category": "Cryptocurrency"},
        {"symbol": "ETH-USD", "name": "Ethereum", "category": "Cryptocurrency"},
        {"symbol": "SOL-USD", "name": "Solana", "category": "Cryptocurrency"},
    ],
    "US Tech & Global": [
        {"symbol": "AAPL", "name": "Apple Inc.", "category": "US Large Cap"},
        {"symbol": "MSFT", "name": "Microsoft Corp", "category": "US Large Cap"},
        {"symbol": "NVDA", "name": "NVIDIA Corp", "category": "US Large Cap"},
        {"symbol": "TSLA", "name": "Tesla Inc.", "category": "US Large Cap"},
        {"symbol": "AMZN", "name": "Amazon.com Inc.", "category": "US Large Cap"},
        {"symbol": "GOOGL", "name": "Alphabet Inc.", "category": "US Large Cap"},
    ],
}

# ---------------------------------------------------------------------------
# 📁 File paths – these always resolve relative to the project root.
# ---------------------------------------------------------------------------
WATCHLIST_FILE = DATA_DIR / "watchlist.json"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"
TRADES_FILE = DATA_DIR / "trades.json"
RECIPIENTS_FILE = DATA_DIR / "recipients.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
SIGNALS_LOG_FILE = DATA_DIR / "signals_log.json"
NOTIFICATIONS_FILE = DATA_DIR / "notifications.json"
GEOPOLITICS_FILE = DATA_DIR / "geopolitics.json"
BACKTEST_FILE = DATA_DIR / "backtest.json"
PREMARKET_PLAN_FILE = DATA_DIR / "premarket_plan.json"
DB_FILE = DATA_DIR / "aim_agent.db"
ADAPTIVE_BEST_PARAMS_FILE = DATA_DIR / "adaptive_best_params.json"
ADAPTIVE_TUNE_LOG_FILE = DATA_DIR / "adaptive_tune_log.json"

# Parameter grid for adaptive auto-tune sweep (combinations tested during auto-tune)
ADAPTIVE_PARAM_GRID = {
    "rsi_oversold": [25, 30, 35],
    "rsi_overbought": [65, 70, 75],
    "volume_ratio": [1.1, 1.2, 1.3],
    "atr_multiplier": [1.5, 2.0, 2.5],
    "buy_threshold": [2, 3],          # score >= N => BUY CANDIDATE
    "geo_weight": [0, 1],             # 0 = ignore geopolitics, 1 = apply ±1 modifier
    "rr_gate": [1.5, 2.0],            # min R:R to auto-buy
}

# ---------------------------------------------------------------------------
# 🛠 Helper: load_settings – env‑var first, then JSON, then hard‑coded default.
# ---------------------------------------------------------------------------
def _env(name, cast=None, default=None):
    """Read an environment variable, optionally casting it, falling back to *default*."""
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return cast(val) if cast else val
    except (ValueError, TypeError):
        return default


def load_json(path, default=None):
    """Load a JSON file; return *default* if it doesn't exist or is malformed."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def load_settings():
    """
    Build the settings dict used by the app.

    Priority order:
    1. Environment variables (``AIM_*`` prefix)
    2. ``data/settings.json`` persisted from a previous run
    3. Hard‑coded defaults defined above in this module.
    """
    # Start from the JSON file if it exists – this preserves user state across runs.
    json_cfg = load_json(SETTINGS_FILE, {})

    # Helper to pull from env, then JSON, then hard default.
    def _setting(key, cast=None, json_key=None, default=None):
        # 1️⃣ env var (e.g. AIM_DAILY_CONTRIBUTION)
        env_val = _env(key, cast=cast)
        if env_val is not None:
            return env_val
        # 2️⃣ JSON file value (e.g. settings["daily_contribution"])
        if json_key is not None and json_cfg.get(json_key) is not None:
            return json_cfg.get(json_key)
        # 3️⃣ hard‑coded module default
        return default

    settings = {
        "daily_contribution": _setting(
            "AIM_DAILY_CONTRIBUTION",
            cast=float,
            json_key="daily_contribution",
            default=DAILY_CONTRIBUTION_DEFAULT,
        ),
        "auto_debit": _setting(
            "AIM_AUTO_DEBIT_PER_STOCK",
            cast=float,
            json_key="auto_debit",
            default=AUTO_DEBIT_PER_STOCK,
        ),
        "auto_trade": _setting(
            "AIM_AUTO_TRADE_ENABLED",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_trade",
            default=AUTO_TRADE_ENABLED_DEFAULT,
        ),
        "auto_sell_stop_loss": _setting(
            "AIM_AUTO_SELL_STOP_LOSS",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_sell_stop_loss",
            default=AUTO_SELL_STOP_LOSS_DEFAULT,
        ),
        "daily_loss_limit": _setting(
            "AIM_DAILY_LOSS_LIMIT",
            cast=float,
            json_key="daily_loss_limit",
            default=DAILY_LOSS_LIMIT_DEFAULT,
        ),
        "daily_profit_target": _setting(
            "AIM_DAILY_PROFIT_TARGET",
            cast=float,
            json_key="daily_profit_target",
            default=DAILY_PROFIT_TARGET_DEFAULT,
        ),
        "require_backtest_validation": _setting(
            "AIM_REQUIRE_BACKTEST_VALIDATION",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="require_backtest_validation",
            default=REQUIRE_BACKTEST_VALIDATION_DEFAULT,
        ),
        "geo_sentiment": _setting(
            "AIM_GEOPOLITICS_SENTIMENT",
            json_key="geo_sentiment",
            default=GEOPOLITICS_SENTIMENT_DEFAULT,
        ),
        "auto_scan": _setting(
            "AIM_AUTO_SCAN",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_scan",
            default=False,
        ),
        "scan_interval_minutes": _setting(
            "AIM_SCAN_INTERVAL_MINUTES",
            cast=int,
            json_key="scan_interval_minutes",
            default=15,
        ),
        "scan_mode": _setting(
            "AIM_SCAN_MODE",
            cast=lambda v: v.strip().lower(),
            json_key="scan_mode",
            default=SCAN_MODE_DEFAULT,
        ),
        "allow_fractional_paper": _setting(
            "AIM_ALLOW_FRACTIONAL_PAPER",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="allow_fractional_paper",
            default=ALLOW_FRACTIONAL_PAPER_DEFAULT,
        ),
        "auto_market_discovery": _setting(
            "AIM_AUTO_MARKET_DISCOVERY",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_market_discovery",
            default=AUTONOMOUS_MARKET_DISCOVERY_DEFAULT,
        ),
        "auto_watchlist_sync": _setting(
            "AIM_AUTO_WATCHLIST_SYNC",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_watchlist_sync",
            default=AUTO_WATCHLIST_SYNC_DEFAULT,
        ),
        "max_watchlist_size": _setting(
            "AIM_MAX_WATCHLIST_SIZE",
            cast=int,
            json_key="max_watchlist_size",
            default=MAX_WATCHLIST_SIZE_DEFAULT,
        ),
        "auto_take_profit": _setting(
            "AIM_AUTO_TAKE_PROFIT",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_take_profit",
            default=AUTO_TAKE_PROFIT_DEFAULT,
        ),
        "take_profit_percent": _setting(
            "AIM_TAKE_PROFIT_PERCENT",
            cast=float,
            json_key="take_profit_percent",
            default=TAKE_PROFIT_PERCENT_DEFAULT,
        ),
        "auto_signal_exit": _setting(
            "AIM_AUTO_SIGNAL_EXIT",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="auto_signal_exit",
            default=AUTO_SIGNAL_EXIT_DEFAULT,
        ),
        "eod_profit_lock": _setting(
            "AIM_EOD_PROFIT_LOCK",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="eod_profit_lock",
            default=EOD_PROFIT_LOCK_DEFAULT,
        ),
        "partial_profit_booking": _setting(
            "AIM_PARTIAL_PROFIT_BOOKING",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="partial_profit_booking",
            default=PARTIAL_PROFIT_BOOKING_DEFAULT,
        ),
        "conviction_sizing": _setting(
            "AIM_CONVICTION_SIZING",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="conviction_sizing",
            default=CONVICTION_SIZING_DEFAULT,
        ),
        "backtest_timeframe": _setting(
            "AIM_BACKTEST_TIMEFRAME",
            cast=lambda v: v.strip().lower(),
            json_key="backtest_timeframe",
            default=BACKTEST_VALIDATION_TIMEFRAME_DEFAULT,
        ),
        "require_positive_backtest": _setting(
            "AIM_REQUIRE_POSITIVE_BACKTEST",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="require_positive_backtest",
            default=REQUIRE_POSITIVE_BACKTEST_DEFAULT,
        ),
        "max_risk_per_trade": _setting(
            "AIM_MAX_RISK_PER_TRADE_PERCENT",
            cast=float,
            json_key="max_risk_per_trade",
            default=MAX_RISK_PER_TRADE_PERCENT,
        ),
        "max_portfolio_exposure": _setting(
            "AIM_MAX_PORTFOLIO_EXPOSURE_PERCENT",
            cast=float,
            json_key="max_portfolio_exposure",
            default=MAX_PORTFOLIO_EXPOSURE_PERCENT,
        ),
        "stop_loss_atr_multiplier": _setting(
            "AIM_STOP_LOSS_ATR_MULTIPLIER",
            cast=float,
            json_key="stop_loss_atr_multiplier",
            default=STOP_LOSS_ATR_MULTIPLIER,
        ),
        "adaptive_enable": _setting(
            "AIM_ADAPTIVE_ENABLE",
            cast=lambda v: v.strip().lower() in {"1", "true", "yes", "y"},
            json_key="adaptive_enable",
            default=ADAPTIVE_ENABLE_DEFAULT,
        ),
        "adaptive_retrain_days": _setting(
            "AIM_ADAPTIVE_RETRAIN_DAYS",
            cast=int,
            json_key="adaptive_retrain_days",
            default=ADAPTIVE_RETRAIN_DAYS_DEFAULT,
        ),
        "last_scan_time": json_cfg.get("last_scan_time"),
        "schema_version": json_cfg.get("schema_version", 1),
    }
    return settings


def save_settings(settings):
    """Persist the given settings dict to ``data/settings.json`` atomically."""
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = SETTINGS_FILE.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, default=str)
    os.replace(tmp_path, SETTINGS_FILE)