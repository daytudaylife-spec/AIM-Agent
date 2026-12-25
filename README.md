# AIM-Agent

A self-sufficient, local-first Indian & global market intelligence and autonomous paper-trading agent.

**No login. No signup. No external server database. No paid AI APIs. Everything stored locally in an auto-created SQLite WAL ledger (`data/aim_agent.db`) with atomic JSON mirrors.**

---

## 🚀 Features Implemented

### Core Trading
1. **Auto ₹1000 Daily Credit** → Every day, ₹1000 is automatically credited to your **Cash Wallet** (paper/virtual money).
2. **Conviction-Weighted Auto Debit (Default Base ₹500)** → When the bot confirms a `BUY CANDIDATE` on an open market, it scales virtual allocation (`1.0x–1.5x` base debit within risk/exposure caps) from Cash Wallet to **Invested Wallet**.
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
16. **Historical Backtesting (`1h / 60d` & `1d / 6mo`)** → Validates strategy on intraday/swing hourly or daily history with Profit Factor, Win Rate, Max Drawdown, and equity curve.
17. **Multi-Strategy Backtest Comparison** → Compare Default, Conservative, and Aggressive parameter sets side-by-side with equity curves.
18. **CSV Export** → Download trades and positions as CSV for external analysis (Excel, etc.).

### Safety & Automation
19. **Daily Circuit Breakers** → Pause auto-trade when daily loss limit or profit target is hit.
20. **1h / 1d Backtest Parity & Profit Factor Gate** → Defaults to `1h (60d)` intraday/swing parity (with `1d / 6mo` fallback), computes Profit Factor, and supports optional positive-expectancy gating (`Return ≥ 0% or PF ≥ 1.0`).
21. **Momentum-Pullback + ADX / VWAP Calibration** → Captures healthy uptrend pullbacks (`EMA20 > EMA50` + RSI pullbacks) with `ADX(14)` trend strength and session `VWAP` alignment.
22. **NSE Exchange Holiday Calendar** → Built-in 2025–2027 NSE holiday schedule (`NSE_HOLIDAYS`, extendable via `AIM_NSE_HOLIDAYS`) so NSE stays closed on holidays while US & 24/7 Crypto remain active.
23. **Conviction Sizing & Partial Profit (+1.5R)** → Scales allocation `1.0x–1.5x` by signal conviction under risk caps and automatically books `50%` at `+1.5R` while ratcheting stop-loss to breakeven.
24. **Local SQLite WAL ACID Ledger (`data/aim_agent.db`)** → Persists `scan_runs → signals → trades` foreign-key lineage alongside JSON mirrors.
25. **Standalone Headless Worker (`core/worker.py`)** → Run autonomous scanning completely independent of the browser UI via `python -m core.worker --interval 15 --mode active_markets`.
26. **Adaptive Auto-Tune & Telegram Alerts** → Parameter sweeps and formatted alerts sent to approved recipients.

---

## 📁 Folder Structure

```
AIM-Agent/
├── app.py                 # Streamlit dashboard router (run this: streamlit run app.py)
├── config.py              # Settings, watchlist, file paths, env var defaults
├── .env                   # Your Telegram bot token (copy from .env.example)
├── requirements.txt       # Python dependencies
├── README.md              # This file
├── core/
│   ├── __init__.py
│   ├── assets/
│   │   └── style.css      # All CSS/design system (extracted from app.py)
│   ├── app_helpers.py     # Shared JSON helpers, watchlist/settings loaders
│   ├── backtest.py        # Historical backtest engine (1h/60d & 1d/6mo + Profit Factor)
│   ├── database.py        # Local SQLite WAL ACID ledger (scan_runs -> signals -> trades)
│   ├── geopolitics.py     # RSS news sentiment + manual override
│   ├── indicators.py      # RSI, EMA, MACD, ATR, ADX, VWAP, support/resistance
│   ├── market_data.py     # yfinance + NSE market/holiday hours + caching
│   ├── market_discovery.py# Full-market geopolitics sector plan & auto-watchlist curation
│   ├── notifications.py   # Telegram Bot API + recipients
│   ├── optimizer.py       # Adaptive learning: param grid, auto-tune
│   ├── paper_trading.py   # 3-wallet engine + partial +1.5R + journaling + CSV export + SQLite sync
│   ├── risk_manager.py    # Position sizing, conviction allocation & exposure limits
│   ├── scan_service.py    # Pure scan cycle logic (no Streamlit, testable)
│   ├── scheduler.py       # Background scanner + geo refresh
│   ├── signal_engine.py   # Pullback continuation + ADX/VWAP + geopolitics modifier
│   ├── ui_components.py   # Shared CommonMark-safe UI widgets & diagnostics
│   └── worker.py          # Standalone headless CLI worker (`python -m core.worker`)
├── pages/                 # Streamlit page modules (each exports a render() fn)
│   ├── __init__.py
│   ├── analytics.py       # Performance analytics page
│   ├── backtest.py        # Historical backtest page
│   ├── dashboard.py       # Dashboard page (wallets, heatmap, signals)
│   ├── geopolitics.py     # Geopolitics sentiment page
│   ├── info.py            # About / agent workflow page
│   ├── portfolio.py       # Portfolio / open positions page
│   ├── run_analysis.py    # Run market analysis page
│   ├── settings.py        # Settings / risk / adaptive learning page
│   ├── telegram_recipients.py  # Telegram notification recipients page
│   ├── trade_history.py   # Trade journaling / CSV export page
│   └── wallet.py          # 3-wallet system page
├── tests/                 # pytest suite (104 tests)
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_app_import.py
│   ├── test_backtest.py
│   ├── test_config.py
│   ├── test_e2e_flow.py
│   ├── test_indicators.py
│   ├── test_market_data.py
│   ├── test_notifications.py
│   ├── test_paper_trading.py
│   ├── test_risk_manager.py
│   ├── test_scan_service.py
│   └── test_signal_engine.py
└── data/                  # Auto-created on first visit/run (DO NOT clear cache/data):
    ├── aim_agent.db       # Local SQLite WAL ACID ledger (portfolio, scan_runs -> signals -> trades)
    ├── watchlist.json
    ├── portfolio.json
    ├── trades.json
    ├── recipients.json
    ├── settings.json
    ├── signals_log.json
    ├── notifications.json
    ├── geopolitics.json
    ├── backtest.json
    ├── premarket_plan.json# Staged holiday / next-market-open NSE stock suggestions
    ├── adaptive_best_params.json
    ├── adaptive_tune_log.json
    └── market_cache/      # Period/interval-isolated OHLCV cache for accurate indicators & holidays
```

---

## 🏗️ Modular Architecture

The codebase is split into four clear layers for maintainability, responsiveness, and testability:

| Layer | Location | Responsibility |
|-------|----------|----------------|
| **Router & Main Nav** | `app.py` | Page config, auto SQLite ACID init (`ensure_sqlite_ledger`), responsive top brand bar + horizontal main navigation menu, shared runtime sync |
| **UI Pages** | `pages/*.py` | 12 responsive Streamlit page modules (`render()` exports) |
| **Shared UI Components** | `core/ui_components.py` | Escaped KPI grids, status cards, diagnostics, cache-preservation notice, interactive signal charts |
| **Core Logic** | `core/*.py` | Thread-safe SQLite WAL + atomic JSON persistence, market/holiday data, ADX/VWAP signal engine, conviction sizing, paper trading, autonomous scheduler |
| **Headless CLI Worker** | `core/worker.py` | Standalone 24/7 autonomous daemon (`python -m core.worker`) independent of browser tabs |
| **CSS** | `core/assets/style.css` | Responsive multi-device CSS (mobile 320px+, tablet, laptop, desktop) |

**Key files:**
- `core/database.py` — Local SQLite WAL ACID ledger (`ensure_sqlite_ledger`, `scan_runs -> signals -> trades` foreign-key lineage), automatically created and backfilled from JSON on first visit.
- `core/scan_service.py` — `ScanService` class + process-wide singleton autonomous runtime (`start_autonomous_scanner`, `stop_autonomous_scanner`, `prepare_holiday_and_next_open_plan`). Pure Python, no Streamlit imports.
- `core/market_discovery.py` — Geopolitics macro regime detection, sector rotation adjustments, full-market universe assembly, holiday/next-open NSE gameplan selection, and autonomous Watchlist promotion/pruning.
- `core/app_helpers.py` — Thread-safe atomic JSON I/O (`DATA_LOCK`), watchlist/settings loaders (honoring `AIM_*` env overrides), persistent notification sync.
- `core/paper_trading.py` — 3-wallet engine with fractional paper support, partial profit booking (`50%` at `+1.5R` + breakeven SL), duplicate-position protection, take-profit, `EXIT REVIEW` exits, and NSE EOD profit lock.
- `pages/dashboard.py` through `pages/info.py` — One module per top-nav tab.

### E2E Autonomous Flow

When you click **▶ Start Auto Agent** in the top header bar (or run `python -m core.worker`):

1. Local SQLite ACID database (`data/aim_agent.db`) is automatically initialized on visit/start and linked with existing JSON snapshots.
2. A process-wide singleton `AutoScanner` thread starts (persisted via `settings.json` so it auto-resumes on restart).
3. Every 15 minutes: refreshes geopolitics sentiment from RSS feeds.
4. At your configured interval (default 15 min in UI/worker, env default `AIM_SCAN_INTERVAL_MINUTES=60`) and mode (`active_markets` for NSE + US + Crypto 24/7, `all_24_7`, or `nse_only`): runs `ScanService.run_scan_cycle()`:
   - Credits daily virtual cash contribution if a new day started.
   - Autonomously runs baseline `1h (60d)` backtest validation (with `1d / 6mo` fallback) when missing/invalidated (unlocking Auto Trade; optionally requires `Return >= 0%` or `Profit Factor >= 1.0`).
   - Refreshes live geopolitics sentiment and derives macro sector regime (`RISK_ON`, `DEFENSIVE_RISK_OFF`, `BALANCED`).
   - **Holiday / Off-Hours Preparation:** When NSE is closed (NSE exchange holiday, weekend, or off-hours), inspects previous trading days' completed OHLCV + geopolitics and stages top suggested NSE stocks into `data/premarket_plan.json` for the next open session (`09:15 IST`, skipping holidays & weekends) **without** placing closed-market NSE buys (`trade_open_markets_only`).
   - **Live Open-Market Execution:** When a market is open (including `24/7` Crypto anytime, US hours, and NSE `09:15–15:30 IST`), concurrently scans the complete `MARKET_UNIVERSE` + open positions + `premarket_staged` candidates + watchlist using `EMA20/50`, pullback RSI, `ADX(14)`, `VWAP`, `MACD`, Volume MA, and open-time geopolitics sector bonuses.
   - Checks daily circuit breakers (loss limit / profit target).
   - Executes Stop-Loss / Trailing-Stop sells, **Partial Profit Booking (`50%` at `+1.5R` + SL → breakeven)**, Auto Take-Profit targets, `EXIT REVIEW` bearish exits, and NSE EOD Profit Lock (`15:05–15:28 IST`).
   - Raises ATR trailing stops on remaining open positions, promotes top discoveries to Watchlist, and auto-buys qualified open-market `BUY CANDIDATE` setups with conviction-weighted sizing (`1.0x–1.5x`).
   - Persists full `scan_runs → signals → trades` lineage into SQLite (`aim_agent.db`) + JSON logs and sends Telegram alerts.

> ⚠️ **Important Notice — Do NOT Clear Browser Site Data or Local `data/` Cache:** Keep `data/market_cache/` (`1h/60d` & `1d/6mo` candles for accurate RSI/EMA/ADX/VWAP/ATR & holiday prior-day prep), `data/aim_agent.db`, `backtest.json`, `premarket_plan.json`, `portfolio.json`, and `settings.json` intact, and keep your system clock in `Asia/Kolkata (IST)`.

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
| `AIM_ALLOW_FRACTIONAL_PAPER` | Allow fractional paper units for high-priced assets | `true` |
| `AIM_SCAN_MODE` | Autonomous market mode (`active_markets`, `all_24_7`, `nse_only`) | `active_markets` |
| `AIM_AUTO_MARKET_DISCOVERY` | Scan complete multi-sector `MARKET_UNIVERSE` | `true` |
| `AIM_AUTO_WATCHLIST_SYNC` | Auto-promote top candidates & prune weak auto entries | `true` |
| `AIM_MAX_WATCHLIST_SIZE` | Max symbols retained in auto-managed watchlist | `35` |
| `AIM_CONVICTION_SIZING` | Scale allocation `1.0x–1.5x` by signal conviction | `true` |
| `AIM_PARTIAL_PROFIT_BOOKING` | Book `50%` at `+1.5R` and move SL to breakeven | `true` |
| `AIM_AUTO_TAKE_PROFIT` | Auto exit on target price or TP % hit | `true` |
| `AIM_TAKE_PROFIT_PERCENT` | Fallback take-profit target (%) | `3.0` |
| `AIM_AUTO_SIGNAL_EXIT` | Auto exit on bearish `EXIT REVIEW` signal | `true` |
| `AIM_EOD_PROFIT_LOCK` | Lock net-positive NSE gains during `15:05–15:28 IST` | `true` |
| `AIM_BACKTEST_TIMEFRAME` | Autonomous validation timeframe (`1h` or `1d`) | `1h` |
| `AIM_REQUIRE_POSITIVE_BACKTEST` | Require Return ≥ 0% or Profit Factor ≥ 1.0 | `false` |
| `AIM_NSE_HOLIDAYS` | Comma-separated extra `YYYY-MM-DD` NSE holidays | `""` |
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

### Pages in the Dashboard (Top Main Navigation)
| Page | Purpose |
|------|---------|
| **Dashboard** | 3-wallet KPIs, Important Cache Notice, Next Market Open Holiday Gameplan, agent transparency, geopolitics, sector heatmap, `ADX`/`VWAP` signals |
| **Wallet** | 3-wallet balances, daily ₹1000 credit, auto trade toggle |
| **Run Analysis** | Full-market or scoped scan with `ADX(14)` / `VWAP`, EMA/RSI/ATR charts & R:R breakdown |
| **Portfolio** | Open positions, current values, partial-profit/breakeven & trailing stop status, equity curve |
| **Trade History** | All simulated buy/sell trades, SQLite ACID `scan → signal → trade` lineage, editable notes, CSV export |
| **Watchlist** | Add/remove NSE stocks, ETFs, gold, penny stocks, crypto, US stocks (manual & auto-added) |
| **Geopolitics** | Refresh RSS sentiment, inspect macro regime, set manual Bullish/Bearish/Neutral |
| **Analytics** | Performance by symbol, win rate, avg P&L, profit factor, efficiency score |
| **Backtest** | Test `1h (60d Intraday/Swing)` or `1d (6mo Daily)` strategy with Profit Factor & multi-strategy comparison |
| **Telegram Recipients** | Manage approved Telegram chat recipients |
| **Settings** | Risk limits, conviction sizing, partial profit booking, holiday-aware health check, SQLite WAL & adaptive tuning |
| **Info** | Architecture, E2E workflow, cache preservation notice, and paper-trading disclaimer |

---

## 🔄 Auto Scanning (`AutoScanner` & Headless Worker)

Click **▶ Start Auto Agent** in the top bar (or run `python -m core.worker --interval 15 --mode active_markets`).
The autonomous scanner runs in a singleton background daemon thread (or standalone CLI process) and:

1. **Refreshes geopolitics** every 15 minutes and derives macro sector adjustments.
2. **Holiday & Off-Hours Prep** — When NSE is closed (NSE Exchange Holidays such as Christmas/Republic Day/Diwali, weekends, or off-hours), inspects previous trading days' completed OHLCV + geopolitics and stages top NSE suggestions for the next open session (`09:15 IST`), holding closed NSE buy orders until open.
3. **Auto-updates trailing stops** — moves ATR trailing stops upward only as price rises.
4. **Auto-sells exits & partial profits** — triggers Stop-Loss/Trailing-Stop sells, `50%` at `+1.5R` partial booking (+ SL moved to breakeven), Take-Profit hits, `EXIT REVIEW` reversals, and NSE EOD Profit Lock (`15:05–15:28 IST`).
5. **Checks daily circuit breakers** — pauses auto‑trading if daily loss limit or profit target is hit.
6. **Live Open-Market Execution** — scans open markets (`active_markets` = NSE `09:15–15:30 IST` + US hours + Crypto `24/7`, `all_24_7`, or `nse_only`), re-checks geopolitics *at open time*, and deploys conviction-weighted virtual capital (`1.0x–1.5x`) on qualified `BUY CANDIDATE` setups.
7. **Logs ACID lineage & sends Telegram alerts** — records `scan_runs → signals → trades` into `data/aim_agent.db` and notifies approved recipients.

> ⚠️ **Important:** Keep either the Streamlit server (`streamlit run app.py`) or headless worker (`python -m core.worker`) running for continuous background cycles, and **do not delete `data/market_cache/` or `data/aim_agent.db`**.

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
Go to **Backtest** page, choose **Backtest Timeframe** (`1h (60d Intraday/Swing)` or `1d (6mo Daily)`), select a symbol, and run historical simulation. Shows total return %, Profit Factor, win rate %, max drawdown %, equity curve, and trade history.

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

### 1. Start the Dashboard or Headless Worker
```powershell
streamlit run app.py
# Or run autonomously without a browser open:
python -m core.worker --interval 15 --mode active_markets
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

Every time the agent runs (manually via **Run Scan Now** or autonomously via **Auto Agent** / `python -m core.worker`), it follows this exact sequence:

| Step | What Happens |
|------|-------------|
| **1. Scheduled & Open-Market Scan** | Runs at your configured interval (default 15m in app) in `active_markets`, `all_24_7`, or `nse_only` mode. Uses `1h` / `1d` OHLCV to compute `RSI`, pullback `EMA20/50`, `ADX(14)`, `VWAP`, `MACD`, `ATR`, Volume MA, and support/resistance. |
| **2. Holiday / Off-Hours Pre-Market Prep** | When NSE is closed (NSE Exchange Holidays, weekends, or off-hours), checks previous trading days' data + geopolitics to stage Top NSE stock suggestions in `premarket_plan.json` for the next open (`09:15 IST`), holding closed NSE buy orders. |
| **3. Geopolitics Sentiment & Regime** | Refreshes live RSS news + manual outlook (`-10` to `+10`) *at scan/open time*, choosing `RISK_ON`, `DEFENSIVE_RISK_OFF`, or `BALANCED` and adjusting sector scores before any buy decisions. |
| **4. Exits, Partial Profit & Trailing Stops** | Executes Stop-Loss/Trailing-Stop sells, `50%` Partial Profit Booking at `+1.5R` (+ SL to breakeven), Take-Profit hits, `EXIT REVIEW` reversals, and NSE EOD Profit Lock (`15:05–15:28 IST`), then ratchets ATR trailing stops upward. |
| **5. Daily Circuit Breakers** | Calculates today's realized P&L. Pauses auto-trading automatically if daily loss limit or profit target is reached. |
| **6. Conviction Auto-Buy & Watchlist Sync** | On open markets, prioritizes confirmed `BUY CANDIDATE` & staged pre-market setups with `R:R >= gate`, allocates `1.0x–1.5x` base debit by conviction, and auto-curates `watchlist.json`. |
| **7. SQLite ACID Lineage & Alerts** | Writes `scan_runs → signals → trades` atomically to `data/aim_agent.db` + JSON mirrors and sends formatted Telegram summaries to approved recipients. |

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
- ✅ No external server database — local SQLite WAL (`data/aim_agent.db`) + atomic JSON mirrors only
- ✅ No paid AI/OpenAI/Claude API keys
- ✅ All data stays in `data/` folder on your computer
- ✅ Telegram Bot Token stored in local `.env` file
- ✅ No real brokerage credentials — paper trading only

---
