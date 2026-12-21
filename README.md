# AIM-Agent

A self-sufficient, local-first Indian market intelligence and paper-trading agent.

**No login. No signup. No external database. No paid AI APIs. Everything stored on your own system in JSON files.**

---

## 🚀 New Vision (Implemented Today)

1. **Auto ₹1000 Daily Credit** → Every day, ₹1000 is automatically credited to your **Cash Wallet** (paper/virtual money).
2. **Auto up to ₹500 Debit per Stock** → When the bot finds a BUY CANDIDATE, it automatically debits up to ₹500 from Cash Wallet and creates a position in the **Invested Wallet**.
3. **3-Wallet System**:
   - **Cash Wallet**: Available cash for new investments
   - **Invested Wallet**: Principal locked in open positions
   - **Gains Wallet**: Realized + Unrealized profit/loss
4. **Geopolitics Sentiment** → Refreshes free RSS news headlines before every market scan. Combines with your manual view (Bullish/Bearish/Neutral) to boost or dampen technical signals.
5. **Historical Backtesting** → Test your signal logic on old performance data (6 months of daily data) before trusting it.
6. **Paper Trading Only** → No real brokerage, no real money. Evaluate your logic first.
7. **Volume Confirmation** → Only BUY CANDIDATE if volume > 1.2× 20-day average. Prevents breakouts without participation. Score +1 when confirmed.
8. **Signal Strength Score (0‑100)** → Normalized conviction from raw -5→+5 score. Shows how strong the signal is, not just what it is.
9. **Risk:Reward ≥ 2:1 Filter** → Before any auto‑buy (scan or manual quick‑buy), require potential gain ≥ 2× risk. Protects capital from low‑quality setups.
10. **Trailing Stop‑Loss** → Each position stores a trailing stop initialized to the entry stop‑loss. Carried forward in price updates; only moves up if price rises, never down.
11. **Outcome‑Ready Logging** → All signal details (signal_strength, risk_reward_ratio, volume_confirmed) captured in `signals_log.json` for post‑scan analysis and future learning loops.
12. **Adaptive Auto-Tune** → Optional learning layer that re-runs parameter sweeps on historical backtest results and auto-applies the best-performing signal thresholds (RSI bands, volume ratio, ATR multiplier, buy threshold, R:R gate) when enabled in Settings.

---

## 📁 Folder Structure

```
AIM-Agent/
├── app.py                 # Streamlit dashboard (run this)
├── config.py              # Settings, watchlist, file paths
├── .env                   # Your Telegram bot token (copy from .env.example)
├── requirements.txt       # Python dependencies
├── README.md              # This file
├── core/
│   ├── __init__.py
│   ├── market_data.py     # yfinance + NSE market hours + caching
│   ├── indicators.py      # RSI, EMA, MACD, ATR, support/resistance
│   ├── signal_engine.py   # Signal classification + geopolitics modifier
│   ├── risk_manager.py    # Position sizing & exposure limits
│   ├── paper_trading.py   # 3-wallet engine (JSON storage)
│   ├── geopolitics.py     # RSS news sentiment + manual override
│   ├── notifications.py   # Telegram Bot API + recipients
│   ├── scheduler.py       # Hourly background scanner + geo refresh
│   ├── optimizer.py       # Adaptive learning: param grid, auto-tune, outcome tracking
│   └── backtest.py        # Historical backtest engine
└── data/                  # Auto-created. All JSON files live here:
    ├── watchlist.json
    ├── portfolio.json
    ├── trades.json
    ├── recipients.json
    ├── settings.json
    ├── signals_log.json
    ├── geopolitics.json
    ├── backtest.json
    ├── adaptive_best_params.json
    ├── adaptive_tune_log.json
    ├── signal_outcomes.json
    └── market_cache/      # Local market data cache
```

---

## 🛠 Installation (Windows / Mac / Laptop)

### 1. Install Python
Download and install **Python 3.12 or newer** from https://python.org  
On Windows, **tick "Add Python to PATH"** during installation.

### 2. Open Terminal in AIM-Agent Folder
```powershell
cd "C:\Users\Avinash A\Downloads\My Files\Personal Project Work\AIM-Agent"
```

### 3. Create Virtual Environment
```powershell
python -m venv .venv
```

### 4. Activate Virtual Environment
**Windows:**
```powershell
.venv\Scripts\activate
```
**Mac/Linux:**
```bash
source .venv/bin/activate
```

### 5. Install Dependencies
```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

### 6. Configure Telegram Bot (for mobile alerts)
1. Open Telegram on your phone.
2. Search for **@BotFather** and start a chat.
3. Send `/newbot`, give it a name, and choose a username ending in `bot`.
4. Copy the **Bot Token** BotFather gives you.
5. Copy `.env.example` to `.env`:
   ```powershell
   copy .env.example .env     # Windows
   cp .env.example .env       # Mac/Linux
   ```
6. Paste your bot token into `.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11
   ```

### 7. Get Your Telegram Chat ID
1. Search for your new bot in Telegram and press **Start**.
2. Send it any message.
3. Open this URL in your browser (replace `YOUR_TOKEN`):
   ```
   https://api.telegram.org/botYOUR_TOKEN/getUpdates
   ```
4. Find the `"chat": {"id": ...}` number — that is your **Chat ID**.
5. In the app, go to **Telegram Recipients** and add this Chat ID.

### 8. Configure via Environment Variables (recommended)
All runtime configuration can be set through environment variables (create a `.env` file or set them in your shell). Env vars take priority over `data/settings.json` and hard‑coded defaults:

| Env Var | Description | Default |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token (from @BotFather) | — |
| `AIM_DAILY_CONTRIBUTION` | Daily auto credit to Cash Wallet (₹) | `1000.0` |
| `AIM_AUTO_DEBIT_PER_STOCK` | Max auto-debit per stock purchase (₹) | `500.0` |
| `AIM_MAX_RISK_PER_TRADE_PERCENT` | Max risk per trade (%) | `0.5` |
| `AIM_MAX_PORTFOLIO_EXPOSURE_PERCENT` | Max portfolio exposure per position (%) | `20.0` |
| `AIM_STOP_LOSS_ATR_MULTIPLIER` | ATR multiplier for stop‑loss | `2.0` |
| `AIM_TRANSACTION_COST_PERCENT` | Transaction cost per trade (%) | `0.05` |
| `AIM_SCAN_INTERVAL_MINUTES` | Auto scanner interval (minutes) | `60` |
| `AIM_GEOPOLITICS_SENTIMENT` | Default geopolitics sentiment | `Neutral` |
| `AIM_GEOPOLITICS_REFRESH_MINUTES` | Geopolitics refresh interval (minutes) | `15` |
| `AIM_AUTO_TRADE_ENABLED` | Enable auto trading (true/false) | `false` |
| `AIM_ADAPTIVE_ENABLE` | Enable adaptive auto‑tune (true/false) | `false` |
| `AIM_ADAPTIVE_RETRAIN_DAYS` | Adaptive retrain interval (days) | `30` |

> 🔐 **Security:** Only `TELEGRAM_BOT_TOKEN` is a true secret — keep it in `.env` and never commit it. All other settings can be configured via env vars or left at defaults; nothing sensitive is stored in `data/settings.json`.

---

## ▶️ Running the Agent

### Start the Dashboard
```powershell
streamlit run app.py
```
This opens `http://localhost:8501` in your browser.

### Pages in the Dashboard
| Page | Purpose |
|------|---------|
| **Dashboard** | Overview, 3 wallets, geopolitics, latest signals, Run Analysis button, Start/Stop Auto Scan |
| **Wallet** | 3-wallet balances, daily ₹1000 credit, auto trade toggle |
| **Run Analysis** | Detailed scan results for every asset in watchlist |
| **Portfolio** | Open positions, current values, stop-loss exit alerts |
| **Trade History** | All simulated buy/sell trades with P&L |
| **Watchlist** | Add/remove NSE stocks, ETFs, gold, penny stocks |
| **Geopolitics** | Refresh RSS sentiment, set manual Bullish/Bearish/Neutral |
| **Backtest** | Test strategy on 6 months of historical data |
| **Telegram Recipients** | Manage who receives alerts |
| **Settings** | Risk parameters, Telegram token, auto debit amount |

---

## 🔄 Auto Scanning (Every Hour)

Click **START AUTO SCANNING** on the Dashboard.  
The agent runs in a background thread and:

1. **Refreshes geopolitics** every 15 minutes (and before every scan).
2. **Scans markets** every hour during NSE market hours (09:15–15:30 IST, Mon–Fri).
3. **Auto-buys** up to ₹500 worth of any BUY CANDIDATE if auto trade is enabled.
4. **Sends Telegram alerts** to your approved recipients.

> ⚠️ **Important:** The Streamlit terminal/window must stay open for auto-scanning to work. If you close it, the background thread stops. For 24/7 cloud deployment later, run `app.py` on a VPS/Cloud server.

## 📡 Full Market Scan (All Segments)

The agent can scan **all market segments** rather than just the watchlist. Go to **Dashboard** and click **"Scan All Segments (Top 15 Each)"** to analyze the top 15 stocks from each segment:

| Segment | Symbols |
|---|---|
| **Stocks** | Top 15 large/mid-cap NSE stocks (RELIANCE.NS, TCS.NS, HDFCBANK.NS, etc.) |
| **ETF** | Top 5 NSE ETFs (NIFTYBEES.NS, BANKBEES.NS, JUNIORBEES.NS, etc.) |
| **Gold** | Top 5 Gold ETFs (GOLDBEES.NS, HDFCGOLD.NS, ICICIGOLD.NS, etc.) |
| **Penny Stocks** | Top 15 penny/small-cap NSE stocks (SUZLON.NS, IDEA.NS, RVNL.NS, etc.) |

The scan runs technical analysis (RSI, EMA, MACD, ATR, volume + geopolitics modifier) on each symbol and flags BUY CANDIDATE signals with R:R ≥ 2:1. Results appear in the **Latest Market Signals** table on Dashboard, grouped by segment.

---

## 🧠 Adaptive Auto-Tune

The agent can auto-tune its signal thresholds from historical backtest results. When **Adaptive Learning** is enabled in **Settings**, the agent periodically re-runs parameter sweeps over:

- **RSI oversold/overbought bands**
- **Volume confirmation ratio** (vs 20-day average)
- **ATR stop-loss multiplier**
- **Buy threshold** (score required for BUY CANDIDATE)
- **Geopolitics weight** (±1 score adjust or ignore)
- **R:R gate** (minimum risk‑reward ratio for auto‑buy)

The best‑performing combo (by expectancy score) is saved to `data/adaptive_best_params.json` and applied to live scans. A minimum trade count is required before a combo is trusted, and the previous best params are retained if no new combo improves expectancy. Tuned params do **not** guarantee future results — always paper‑trade first.

For details on how to enable and configure this, see the **Settings** page in the app.

---

## 💰 How the 3-Wallet Strategy Works

1. **Cash Wallet**: Starts at ₹0. Every day, +₹1000 is credited automatically.
2. **Invested Wallet**: When the bot buys a stock (₹500 auto debit), money moves from Cash → Invested.
3. **Gains Wallet**: Shows your profit/loss. When a stock rises, gains increase. When you sell at profit, realized gain moves here.

**Example:**
- Day 1: Cash Wallet = ₹1000
- Bot finds RELIANCE BUY CANDIDATE at ₹2500 → Auto debit ₹500 → Buy 0 shares? Actually ₹500/₹2500 = 0 shares (too expensive). Bot waits for affordable stock.
- Bot finds IDEA at ₹15 → Buy 33 shares = ₹495 → Cash: ₹505, Invested: ₹495
- IDEA rises to ₹18 → Gains Wallet shows ₹99 profit (₹594 current - ₹495 invested)

---

## 📊 Backtesting

Before using the bot live, go to **Backtest** page, select a symbol, and run historical simulation. This shows:
- Total return %
- Win rate %
- Max drawdown %
- Equity curve chart
- Trade history

Use this to evaluate whether your signal logic actually works on old data.

---

## 🪙 Adding Penny Stocks

Penny stocks are already included in the default watchlist (e.g., SUZLON.NS, IDEA.NS, RVNL.NS, YESBANK.NS, GMRINFRA.NS).  
To add more:
1. Go to **Watchlist** page in the app.
2. Enter the NSE symbol (must end with `.NS`), name, and select "Penny/Small Cap".
3. Click **Add**.

> ⚠️ Penny stocks are extremely volatile and speculative. Use paper trading only until you are confident.

---

## 🔮 Expanding in the Future

The architecture is modular. You can easily add:
- **New indicators:** Edit `core/indicators.py`
- **New markets:** Add symbols to watchlist (e.g., `.BO` for BSE)
- **New signal logic:** Edit `core/signal_engine.py`
- **Real brokerage:** Replace `core/paper_trading.py` with a real broker API (after SEBI compliance)
- **AI/LLM layer:** Add optional natural language explanations later (no paid API required for core function)

---

## 🛡️ Safety & Privacy

- ✅ No login/signup required
- ✅ No external database (SQL, cloud, etc.)
- ✅ No paid AI/OpenAI/Claude API keys
- ✅ All data stays in `data/` folder on your computer
- ✅ Telegram Bot Token stored in local `.env` file
- ✅ No real brokerage credentials — paper trading only

---

## ⚠️ Disclaimer

This software is for **educational and research purposes only**. It does not provide financial advice, does not execute real trades, and does not guarantee profits. The Indian stock market involves risk, especially penny stocks. Geopolitics sentiment is based on free RSS headlines and manual input — it is not a reliable predictor of market movements. Consult a SEBI-registered financial advisor before investing real money.

---