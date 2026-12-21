import pandas as pd
import json
from datetime import datetime
from config import IST, BACKTEST_FILE
from core.market_data import fetch_daily_history
from core.signal_engine import analyze_asset
from core.geopolitics import refresh_geopolitics

def run_backtest(symbol, period="6mo", initial_capital=10000, geo_score=0, params=None):
    """
    Simple historical backtest using deterministic signals.
    Buys when BUY CANDIDATE, sells when EXIT REVIEW or stop loss hit.
    Returns performance metrics.
    """
    df = fetch_daily_history(symbol, period=period)
    if df is None or df.empty or len(df) < 100:
        return None

    close = df['Close']
    high = df['High']
    low = df['Low']

    capital = initial_capital
    position = 0
    entry_price = 0
    trades = []
    equity_curve = []

    for i in range(50, len(df)):
        slice_df = df.iloc[:i+1]
        analysis = analyze_asset(symbol, slice_df, geopolitics_score=geo_score, params=params)
        price = float(close.iloc[i])

        # Update equity curve
        if position > 0:
            equity = capital + position * price
        else:
            equity = capital
        equity_curve.append({"date": str(df.index[i].date()), "equity": round(equity, 2)})

        # Stop loss check
        if position > 0 and entry_price > 0 and analysis["stop_loss"] and price <= analysis["stop_loss"]:
            proceeds = position * price
            pnl = proceeds - (position * entry_price)
            capital += proceeds
            trades.append({
                "type": "SELL (SL)",
                "symbol": symbol,
                "price": price,
                "pnl": round(pnl, 2),
                "date": str(df.index[i].date())
            })
            position = 0
            entry_price = 0
            continue

        # Signal-based exit
        if position > 0 and analysis["signal"] == "EXIT REVIEW":
            proceeds = position * price
            pnl = proceeds - (position * entry_price)
            capital += proceeds
            trades.append({
                "type": "SELL (Signal)",
                "symbol": symbol,
                "price": price,
                "pnl": round(pnl, 2),
                "date": str(df.index[i].date())
            })
            position = 0
            entry_price = 0
            continue

        # Buy signal
        if position == 0 and analysis["signal"] == "BUY CANDIDATE" and analysis["price"]:
            # Use 10% of capital per trade
            invest = capital * 0.10
            if invest > 0:
                qty = int(invest / price)
                if qty > 0:
                    cost = qty * price
                    capital -= cost
                    position = qty
                    entry_price = price
                    trades.append({
                        "type": "BUY",
                        "symbol": symbol,
                        "price": price,
                        "qty": qty,
                        "date": str(df.index[i].date())
                    })

    # Close any open position at end
    if position > 0:
        final_price = float(close.iloc[-1])
        proceeds = position * final_price
        pnl = proceeds - (position * entry_price)
        capital += proceeds
        trades.append({
            "type": "SELL (End)",
            "symbol": symbol,
            "price": final_price,
            "pnl": round(pnl, 2),
            "date": str(df.index[-1].date())
        })

    total_return = round(((capital - initial_capital) / initial_capital) * 100, 2)
    win_trades = [t for t in trades if t.get("pnl", 0) > 0]
    loss_trades = [t for t in trades if t.get("pnl", 0) < 0]
    win_rate = round((len(win_trades) / len(trades)) * 100, 2) if trades else 0
    max_equity = max([e["equity"] for e in equity_curve], default=initial_capital)
    min_equity = min([e["equity"] for e in equity_curve], default=initial_capital)
    max_drawdown = round(((max_equity - min_equity) / max_equity) * 100, 2) if max_equity > 0 else 0

    result = {
        "symbol": symbol,
        "initial_capital": initial_capital,
        "final_capital": round(capital, 2),
        "total_return_percent": total_return,
        "total_trades": len(trades),
        "win_rate_percent": win_rate,
        "max_drawdown_percent": max_drawdown,
        "trades": trades,
        "equity_curve": equity_curve
    }

    # Persist backtest results to JSON
    try:
        BACKTEST_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(BACKTEST_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, default=str)
    except Exception:
        pass

    return result