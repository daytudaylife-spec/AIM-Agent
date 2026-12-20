import os
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

MARKET_CACHE_DIR = DATA_DIR / "market_cache"
MARKET_CACHE_DIR.mkdir(parents=True, exist_ok=True)

IST = ZoneInfo("Asia/Kolkata")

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

DAILY_CONTRIBUTION_DEFAULT = 1000.0          # ₹1000 auto daily credit to Cash Wallet
AUTO_DEBIT_PER_STOCK = 300.0                 # ₹300 auto debit per stock purchase
MAX_RISK_PER_TRADE_PERCENT = 0.5
MAX_PORTFOLIO_EXPOSURE_PERCENT = 20.0
STOP_LOSS_ATR_MULTIPLIER = 2.0
TRANSACTION_COST_PERCENT = 0.05
SCAN_INTERVAL_MINUTES = 60
GEOPOLITICS_SENTIMENT_DEFAULT = "Neutral"    # Bullish / Bearish / Neutral
GEOPOLITICS_REFRESH_MINUTES = 15             # Refresh geopolitics every 15 mins
AUTO_TRADE_ENABLED_DEFAULT = False           # Safety: off by default

WATCHLIST_FILE = DATA_DIR / "watchlist.json"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"
TRADES_FILE = DATA_DIR / "trades.json"
RECIPIENTS_FILE = DATA_DIR / "recipients.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
SIGNALS_LOG_FILE = DATA_DIR / "signals_log.json"
GEOPOLITICS_FILE = DATA_DIR / "geopolitics.json"
BACKTEST_FILE = DATA_DIR / "backtest.json"

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")