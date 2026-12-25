"""Info page — architecture, responsive navigation, autonomous workflow."""
import streamlit as st

from core.app_helpers import load_settings
from core.ui_components import cache_preservation_notice, page_header, section_divider, section_header


def render(push_notification):
    """Render the responsive Info page."""
    settings = load_settings()
    interval = int(settings.get("scan_interval_minutes", 15))
    scan_mode = settings.get("scan_mode", "active_markets")

    page_header(
        "ℹ️ About AIM-Agent",
        "Self-hosted, local-first autonomous market intelligence & paper-trading agent",
    )

    section_header("How It Works")
    st.markdown(
        """
        1. **Top Main Navigation**: All 12 modules live in the responsive top main navigation bar — usable across phones, tablets, laptops, and wide monitors without a hidden sidebar.
        2. **Market Data & NSE Holidays**: Fetches OHLCV data for NSE stocks, ETFs, Gold ETFs, Penny Stocks, Crypto (`BTC-USD`, `ETH-USD`), and US Stocks via Yahoo Finance with period/interval-isolated caching and built-in 2025–2027 NSE Exchange Holiday awareness.
        3. **Calibrated Signal Engine**: Combines uptrend pullback continuation (`EMA20 > EMA50` + healthy RSI pullbacks), `ADX(14)` trend strength, session `VWAP`, `MACD`, `ATR`, Volume MA, and Geopolitics modifier.
        4. **Conviction Sizing & Risk:Reward Gate**: Scales allocation `1.0x–1.5x` by signal conviction under risk/exposure caps and gates trades on R:R to structural resistance.
        5. **3-Wallet Ledger & SQLite ACID Lineage**: Stores state atomically in local SQLite WAL (`data/aim_agent.db`) + JSON mirrors with full `scan_runs → signals → trades` lineage.
        6. **Partial Profit (+1.5R) & Trailing Stops**: Books `50%` at `+1.5R` and moves Stop-Loss to breakeven, ratchets ATR trailing stops upward only, and runs NSE EOD Profit Lock (`15:05–15:28 IST`).
        7. **Daily Circuit Breakers**: Pauses auto-trading when daily realized loss limit or profit target is reached.
        8. **1h / 1d Backtest Parity Gate**: Autonomous validation defaults to `1h (60d)` intraday/swing parity (with `1d / 6mo` fallback), Profit Factor, and optional positive-expectancy gate.
        9. **Headless Worker & Journal**: Run `python -m core.worker --interval 15 --mode active_markets` even without a browser open, plus editable trade notes & CSV export.
        """
    )

    section_divider()
    section_header(f"Autonomous Workflow (Current: every {interval}m • mode `{scan_mode}`)")
    st.markdown(
        """
        When **Auto Agent** is active, a single shared background daemon persists across browser refreshes and tabs:
        - **Step 1 — Daily Cash Credit**: Automatically adds your daily virtual contribution once per day.
        - **Step 2 — Autonomous Backtest Validation**: If `backtest.json` is missing or fails validation, the agent automatically runs a `1h (60d)` parity backtest (with `1d / 6mo` fallback) & Profit Factor check to unlock Auto Trade.
        - **Step 3 — Holiday / Off-Hours Previous-Day Prep**: On NSE holidays & weekends, analyzes previous trading days' OHLCV + geopolitics and stages top suggested NSE stocks in `premarket_plan.json` for the next market open (`09:15 IST`, skipping holidays & weekends) without placing closed-market NSE buys.
        - **Step 4 — Market-Open Geopolitics Check & Discovery**: Once a market opens (including `09:15 IST` NSE open, US hours, and `24/7` Crypto), refreshes live geopolitics *at that time*, re-evaluates prepared suggestions alongside the complete `MARKET_UNIVERSE`, and promotes aligned winners into Watchlist.
        - **Step 5 — Exits, Partial Profit (+1.5R) & EOD Profit Lock**: Books `50%` at `+1.5R` (moving SL to breakeven), executes Stop-Loss/Trailing-Stop exits, Target Take-Profit hits, `EXIT REVIEW` reversals, and banks net-positive NSE gains during `15:05–15:28 IST` before EOD close.
        - **Step 6 — Conviction Auto-Buy, SQLite Lineage & Alerts**: Ranks open-market `BUY CANDIDATE` setups (holding closed NSE buys via `trade_open_markets_only`), sizes allocation `1.0x–1.5x` by conviction, records `scan_runs → signals → trades` into `data/aim_agent.db`, and sends Telegram summaries.
        """
    )

    section_divider()
    cache_preservation_notice()
    st.warning(
        "**Paper Trading Disclaimer:** Virtual funds only — no real money, no brokerage integration, and not financial advice."
    )
