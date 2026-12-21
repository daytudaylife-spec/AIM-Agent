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
AUTO_DEBIT_PER_STOCK = 500.0                 # ₹500 max auto debit per stock purchase
MAX_RISK_PER_TRADE_PERCENT = 0.5
MAX_PORTFOLIO_EXPOSURE_PERCENT = 20.0
STOP_LOSS_ATR_MULTIPLIER = 2.0
TRANSACTION_COST_PERCENT = 0.05
SCAN_INTERVAL_MINUTES = 60
GEOPOLITICS_SENTIMENT_DEFAULT = "Neutral"    # Bullish / Bearish / Neutral
GEOPOLITICS_REFRESH_MINUTES = 15             # Refresh geopolitics every 15 mins
AUTO_TRADE_ENABLED_DEFAULT = False           # Safety: off by default

# Segmented symbol lists for full-market scan
# Each symbol should have .NS suffix for NSE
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
        {"symbol": "CIPLA.NS", "name": "Cognizant", "category": "Large Cap"},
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
        {"symbol": "EssarOil.NS", "name": "Essar Oil", "category": "Penny/Small Cap"},
        {"symbol": "AlokInd.NS", "name": "Alok Industries", "category": "Penny/Small Cap"},
        {"symbol": "Jaiprakash.NS", "name": "Jaiprakash Associates", "category": "Penny/Small Cap"},
        {"symbol": "Strides.NS", "name": "Strides Pharma", "category": "Penny/Small Cap"},
        {"symbol": "TATAELX.NS", "name": "Tata Elxsi", "category": "Penny/Small Cap"},
        {"symbol": "MOTHERSON.NS", "name": "Adani Enterprises", "category": "Large Cap"},
        {"symbol": "CIPLA.NS", "name": "Cognizant", "category": "Large Cap"},
    ],
}

WATCHLIST_FILE = DATA_DIR / "watchlist.json"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"
TRADES_FILE = DATA_DIR / "trades.json"
RECIPIENTS_FILE = DATA_DIR / "recipients.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
SIGNALS_LOG_FILE = DATA_DIR / "signals_log.json"
GEOPOLITICS_FILE = DATA_DIR / "geopolitics.json"
BACKTEST_FILE = DATA_DIR / "backtest.json"

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# ---------------- Adaptive / Learning Layer ----------------
# Safety: off by default. When ON, signal thresholds auto-tune from backtest results.
ADAPTIVE_ENABLE_DEFAULT = False
ADAPTIVE_RETRAIN_DAYS_DEFAULT = 30           # Re-tune every N days
ADAPTIVE_MIN_TRADES_DEFAULT = 10             # Min trades before trusting an optimized param set
ADAPTIVE_SCORE_WIN_DEFAULT = 1.0             # Weight for win rate in expectancy score
ADAPTIVE_SCORE_RETURN_DEFAULT = 1.0          # Weight for total return in expectancy score
ADAPTIVE_SCORE_DD_DEFAULT = -0.5             # Weight for max drawdown (penalty) in expectancy score

# Parameter grid for sweep (combinations tested during auto-tune)
ADAPTIVE_PARAM_GRID = {
    "rsi_oversold": [25, 30, 35],
    "rsi_overbought": [65, 70, 75],
    "volume_ratio": [1.1, 1.2, 1.3],
    "atr_multiplier": [1.5, 2.0, 2.5],
    "buy_threshold": [2, 3],          # score >= N => BUY CANDIDATE
    "geo_weight": [0, 1],             # 0 = ignore geopolitics, 1 = apply ±1 modifier
    "rr_gate": [1.5, 2.0],            # min R:R to auto-buy
}

# Best params discovered by auto-tune (persisted to settings)
ADAPTIVE_BEST_PARAMS_FILE = DATA_DIR / "adaptive_best_params.json"
ADAPTIVE_TUNE_LOG_FILE = DATA_DIR / "adaptive_tune_log.json"