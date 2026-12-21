# AIM-Agent

A self-sufficient, local-first Indian market intelligence and paper-trading agent.

**No login. No signup. No external database. No paid AI APIs. Everything stored on your own system in JSON files.**

---

## 🚀 Features Implemented

### Core Trading
1. **Auto ₹1000 Daily Credit** → Every day, ₹1000 is automatically credited to your **Cash Wallet** (paper/virtual money).
2. **Auto up to ₹500 Debit per Stock** → When the bot finds a BUY CANDIDATE, it automatically debits up to ₹500 from Cash Wallet and creates a position in the **Invested Wallet**.
3. **3-Wallet System**:
   - **Cash Wallet**: Available cash for new investments
   - **Invested Wallet**: Principal locked in open positions
   - **Gains Wallet**: Realized + Unrealized profit/loss (realized gains preserved across price updates)
4. **Trade Journaling** → Add notes to every BUY/SELL trade to document your thesis. Edit notes anytime from Trade History.
5. **Trailing Stop Automation** → Trailing stop auto-adjusts upward as price rises (never moves down). Uses ATR-based calculation or 5% fallback.
6. **Auto Sell Stop-Losses** → Automatically sells positions when price ≤ stop-loss OR trailing stop. Downside protection without manual intervention.

### Market Coverage
7. **NSE Stocks, ETFs, Gold ETFs, Penny Stocks** → Full Indian market coverage
8. **Crypto** → BTC-USD, ETH-USD support
9. **US Stocks** → AAPL, TSLA, NVDA support
10. **Sector Heatmap** → Visual buy signal % by category (Stocks, ETF, Gold, Penny, Crypto, US Stocks)

### Signal Engine
11. **Geopolitics Sentiment** → Refreshes free RSS news headlines before every market scan. Combines with manual Bullish/Bearish/Neutral view.
12. **Volume Confirmation** → Only BUY CANDIDATE if volume > 1.2× 20-day average.
13. **Signal Strength Score (0‑100)** → Normalized conviction from raw score.
14. **Risk:Reward ≥ 2:1 Filter** → Auto-buy only if potential gain ≥ 2× risk.

### Analytics & Testing
15. **Performance Analytics** → Win rate, avg P&L, total P&L by symbol with win-rate bar chart.
16. **Historical Backtesting** → Test on 6 months of daily data with equity curve.
17. **Multi-Strategy Backtest Comparison** → Compare Default, Conservative, and Aggressive parameter sets side-by-side with equity curves.
18. **CSV Export** → Download trades and positions as CSV for external analysis (Excel, etc.).

### Safety & Automation
19. **Daily Circuit Breakers** → Pause auto-trade when daily loss limit or profit target is hit.
20. **Backtest Validation Gate** → Auto Trade cannot be enabled until a backtest is run.
21. **Adaptive Auto-Tune** → Re-runs parameter sweeps and applies best-performing thresholds.
22. **Telegram Alerts** → Scan results, auto-buys, stop-loss sells, trailing stop updates sent to approved recipients.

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
│   ├── paper_trading.py   # 3-wallet engine + journaling + CSV export + trailing stops
│   ├── geopolitics.py     # RSS news sentiment + manual override
│   ├── notifications.py   # Telegram Bot API + recipients
│   ├── scheduler.py       # Hourly background scanner + geo refresh
│   ├── optimizer.py       # Adaptive learning: param grid, auto-tune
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
| `AIM_AUTO_SELL_STOP_LOSS` | Auto sell stop‑losses (true/false) | `true` |
| `AIM_DAILY_LOSS_LIMIT` | Daily loss limit in ₹ (pause auto‑trade if hit) | `500.0` |
| `AIM_DAILY_PROFIT_TARGET` | Daily profit target in ₹ (pause auto‑trade if hit) | `1000.0` |
| `AIM_REQUIRE_BACKTEST_VALIDATION` | Require backtest before enabling auto‑trade (true/false) | `true` |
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
| **Dashboard** | Overview, 3 wallets, geopolitics, sector heatmap, latest signals, Run Analysis button, Start/Stop Auto Scan |
| **Wallet** | 3-wallet balances, daily ₹1000 credit, auto trade toggle |
| **Run Analysis** | Detailed scan results for every asset in watchlist |
| **Portfolio** | Open positions, current values, stop-loss/trailing stop exit alerts, equity curve |
| **Trade History** | All simulated buy/sell trades with P&L, trade journaling notes, CSV export |
| **Watchlist** | Add/remove NSE stocks, ETFs, gold, penny stocks, crypto, US stocks |
| **Geopolitics** | Refresh RSS sentiment, set manual Bullish/Bearish/Neutral |
| **Analytics** | Performance by symbol, win rate, avg P&L, win-rate bar chart |
| **Backtest** | Test strategy on 6 months of historical data, multi-strategy comparison |
| **Telegram Recipients** | Manage who receives alerts |
| **Settings** | Risk parameters, Telegram token, auto debit, auto sell stop-loss, daily limits, backtest validation gate |

---

## 🔄 Auto Scanning (Every Hour)

Click **START AUTO SCANNING** on the Dashboard.  
The agent runs in a background thread and:

1. **Refreshes geopolitics** every 15 minutes (and before every scan).
2. **Auto-updates trailing stops** — moves stop-loss up as price rises (never down).
3. **Auto-sells stop‑losses** — sells any open position whose current price ≤ stop‑loss or trailing stop.
4. **Checks daily circuit breakers** — pauses auto‑trading if daily loss limit or profit target is hit.
5. **Scans markets** every hour during NSE market hours (09:15–15:30 IST, Mon–Fri).
6. **Auto-buys** up to ₹500 worth of any BUY CANDIDATE if auto trade is enabled (requires backtest validation first).
7. **Sends Telegram alerts** to your approved recipients.

> ⚠️ **Important:** The Streamlit terminal/window must stay open for auto-scanning to work. If you close it, the background thread stops. For 24/7 cloud deployment later, run `app.py` on a VPS/Cloud server.

---

## 📊 Market Coverage

The default watchlist includes:

| Segment | Example Symbols |
|---|---|
| **Stocks (NSE)** | RELIANCE.NS, TCS.NS, HDFCBANK.NS, INFY.NS, ICICIBANK.NS |
| **ETF (NSE)** | NIFTYBEES.NS, BANKBEES.NS, JUNIORBEES.NS |
| **Gold ETF (NSE)** | GOLDBEES.NS, HDFCGOLD.NS, ICICIGOLD.NS |
| **Penny/Small Cap (NSE)** | SUZLON.NS, IDEA.NS, RVNL.NS, YESBANK.NS, GMRINFRA.NS |
| **Cryptocurrency** | BTC-USD, ETH-USD |
| **US Stocks** | AAPL, TSLA, NVDA |

Add any yfinance-compatible symbol via the **Watchlist** page.

---

## 🧠 Adaptive Auto-Tune

The agent can auto-tune its signal thresholds from historical backtest results. When **Adaptive Learning** is enabled in **Settings**, the agent periodically re-runs parameter sweeps over:

- **RSI oversold/overbought bands**
- **Volume confirmation ratio** (vs 20-day average)
- **ATR stop-loss multiplier**
- **Buy threshold** (score required for BUY CANDIDATE)
- **Geopolitics weight** (±1 score adjust or ignore)
- **R:R gate** (minimum risk‑reward ratio for auto‑buy)

The best‑performing combo (by expectancy score) is saved to `data/adaptive_best_params.json` and applied to live scans.

---

## 💰 How the 3-Wallet Strategy Works

1. **Cash Wallet**: Starts at ₹0. Every day, +₹1000 is credited automatically.
2. **Invested Wallet**: When the bot buys a stock (₹500 auto debit), money moves from Cash → Invested.
3. **Gains Wallet**: Shows your profit/loss. Realized gains are preserved across price updates; unrealized gains/losses from open positions are added.

**Example:**
- Day 1: Cash Wallet = ₹1000
- Bot finds IDEA at ₹15 → Auto debit ₹500 → Buy 33 shares = ₹495 → Cash: ₹505, Invested: ₹495
- IDEA rises to ₹18 → Gains Wallet shows ₹99 profit (₹594 current - ₹495 invested)
- Trailing stop auto-adjusts upward as price rises

---

## 📊 Backtesting

### Single Symbol Backtest
Go to **Backtest** page, select a symbol, and run historical simulation. Shows total return %, win rate %, max drawdown %, equity curve, and trade history.

### Multi-Strategy Comparison
Compare **Default**, **Conservative**, and **Aggressive** parameter sets side-by-side:
- **Conservative**: Higher RSI thresholds, higher ATR multiplier, higher buy threshold (fewer but higher-quality trades)
- **Aggressive**: Lower RSI thresholds, lower ATR multiplier, lower buy threshold (more frequent trades)
- View equity curves for all strategies simultaneously to pick the best performer.

---

## 🪙 Adding Symbols

To add symbols to your watchlist:
1. Go to **Watchlist** page in the app.
2. Enter any yfinance-compatible symbol (e.g., `RELIANCE.NS`, `BTC-USD`, `AAPL`), name, and category.
3. Click **Add**.

> ⚠️ Penny stocks and crypto are extremely volatile. Use paper trading only until you are confident.

---

## 📈 Trade Journaling

Every BUY and SELL trade can have notes attached:
- When paper buying from the Dashboard, enter notes in the text field
- When selling from Portfolio, enter notes
- Edit notes anytime from **Trade History** page
- Use notes to document: "Bullish breakout", "Target reached", "Stop loss hit", etc.

---

## 📥 CSV Export

From **Trade History** page:
- **Download Trades CSV** — All BUY/SELL trades with notes, prices, P&L
- **Download Positions CSV** — All open positions with current values

Use these files in Excel, Google Sheets, or any analysis tool.

---

## 🔮 Expanding in the Future

The architecture is modular. You can easily add:
- **New indicators:** Edit `core/indicators.py`
- **New markets:** Add symbols to `SEGMENT_SYMBOLS` in `config.py`
- **New signal logic:** Edit `core/signal_engine.py`
- **Real brokerage:** Replace `core/paper_trading.py` with a real broker API (after SEBI compliance)
- **AI/LLM layer:** Add optional natural language explanations later (no paid API required for core function)

---

## 🚀 Auto Trading Setup & Workflow

### 1. Start the Dashboard
```powershell
streamlit run app.py
```

### 2. Validate with Backtest
Go to **Backtest** page and run at least one backtest (required before enabling Auto Trade).

### 3. Enable Auto Trade
Go to **Settings** → Enable **Auto Trade** (up to ₹500 per stock).

### 4. Start Auto-Scanning
In the Dashboard, click **▶ START AUTO SCANNING**.

### 5. Monitor & Journal
- Check **Dashboard** for signals and wallet balances
- Check **Portfolio** for trailing stop status
- Add notes to trades in **Trade History**
- Review performance in **Analytics**

---

## 🔄 Agent Workflow — What Happens During Every Scan

Every time the agent runs (manually via **RUN MARKET ANALYSIS NOW** or automatically every 15 minutes during NSE market hours), it follows this exact sequence:

| Step | What Happens |
|------|-------------|
| **1. Scan Every 15 Minutes** | Runs only Mon–Fri, 09:15–15:30 IST (NSE hours). Scans all watchlist symbols (NSE stocks, ETFs, Gold ETFs, Penny/Small Caps, Crypto, US Stocks) and calculates RSI, EMA, MACD, ATR, volume, support/resistance for each. |
| **2. Refresh Geopolitics Sentiment** | Pulls free RSS news headlines and combines with your manual Bullish/Bearish/Neutral view. Produces a sentiment score (-10 to +10) that boosts or dampens technical signals for that scan cycle. |
| **3. Auto-Sell Stop-Losses** | Checks all open positions. Automatically sells any position where current price ≤ stop-loss OR trailing stop. Funds return to Cash Wallet. Sends Telegram alert. |
| **4. Check Daily Circuit Breakers** | Calculates today's realized P&L. If daily loss limit is hit → auto-trading pauses for the day. If daily profit target is hit → auto-trading pauses for the day (locks in gains). |
| **5. Auto-Buy on Qualified Signals** | For each BUY CANDIDATE signal: checks R:R ≥ 2:1, checks available Cash Wallet, auto-debits up to ₹500 per stock, creates a position with trailing stop initialized at entry stop-loss. |
| **6. Send Telegram Alerts** | Sends complete scan summary to all approved recipients: market status, wallet balances, geopolitics sentiment, all BUY CANDIDATE signals, and any auto-sell stop-loss executions. |

### ⚠️ Paper Trading Mode — Virtual Money Only
- **No real money**, **no real brokerage**, **no real trades**.
- Every debit and credit is virtual (₹1000 daily credit, ₹500 max per stock auto-debit).
- Use this to test and validate your signal logic before considering any real capital.

---

## ⚠️ Disclaimer

This software is for **educational and research purposes only**. It does not provide financial advice, does not execute real trades, and does not guarantee profits. The Indian stock market involves risk, especially penny stocks and crypto. Geopolitics sentiment is based on free RSS headlines and manual input — it is not a reliable predictor of market movements. Consult a SEBI-registered financial advisor before investing real money.

---

## 🛡️ Safety & Privacy

- ✅ No login/signup required
- ✅ No external database (SQL, cloud, etc.)
- ✅ No paid AI/OpenAI/Claude API keys
- ✅ All data stays in `data/` folder on your computer
- ✅ Telegram Bot Token stored in local `.env` file
- ✅ No real brokerage credentials — paper trading only

---
