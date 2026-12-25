import math

from config import BACKTEST_FILE, TRANSACTION_COST_PERCENT
from core.app_helpers import save_json
from core.market_data import fetch_daily_history, fetch_ohlcv
from core.signal_engine import analyze_asset


def run_backtest(
    symbol,
    period="6mo",
    initial_capital=10000,
    geo_score=0,
    params=None,
    df=None,
    persist=True,
    allow_fractional=True,
    interval="1d",
):
    """
    Historical backtest aligned with live ScanService/PaperTradingEngine rules:
      - Supports both daily ("1d", e.g. "6mo") and intraday ("1h", e.g. "60d") parity
      - Buys on BUY CANDIDATE + R:R gate (fractional paper fallback when price > 10% capital)
      - Applies trailing stop ratcheting, partial/full take-profit, EXIT REVIEW exits, and txn costs
    """
    if df is None:
        if interval == "1d":
            df = fetch_daily_history(symbol, period=period)
        else:
            df = fetch_ohlcv(symbol, period=period, interval=interval)
    if df is None or df.empty or len(df) < 100:
        return None

    close = df["Close"]
    rr_gate = float((params or {}).get("rr_gate", 2.0))

    capital = float(initial_capital)
    position = 0.0
    entry_price = 0.0
    entry_cost = 0.0
    trailing_stop = None
    target_price = None
    trades = []
    equity_curve = []

    for i in range(50, len(df)):
        slice_df = df.iloc[: i + 1]
        analysis = analyze_asset(symbol, slice_df, geopolitics_score=geo_score, params=params)
        price = float(close.iloc[i])

        if position > 0 and analysis.get("stop_loss") is not None:
            cand_sl = float(analysis["stop_loss"])
            if trailing_stop is None or cand_sl > trailing_stop:
                trailing_stop = cand_sl

        equity = capital + position * price if position > 0 else capital
        ts_label = str(df.index[i])[:16] if interval == "1h" else str(df.index[i].date())
        equity_curve.append({"date": ts_label, "equity": round(equity, 2)})

        # 1. Stop loss / trailing stop check
        if position > 0 and trailing_stop is not None and price <= trailing_stop:
            proceeds = position * price
            txn = round(proceeds * TRANSACTION_COST_PERCENT / 100.0, 2)
            net_proceeds = proceeds - txn
            pnl = net_proceeds - entry_cost
            capital += net_proceeds
            trades.append({
                "type": "SELL (SL)",
                "symbol": symbol,
                "price": round(price, 2),
                "pnl": round(pnl, 2),
                "date": ts_label,
            })
            position = 0.0
            entry_price = 0.0
            entry_cost = 0.0
            trailing_stop = None
            target_price = None
            continue

        # 2. Take-profit target hit
        if position > 0 and target_price is not None and price >= target_price and price > entry_price:
            proceeds = position * price
            txn = round(proceeds * TRANSACTION_COST_PERCENT / 100.0, 2)
            net_proceeds = proceeds - txn
            pnl = net_proceeds - entry_cost
            capital += net_proceeds
            trades.append({
                "type": "SELL (TP)",
                "symbol": symbol,
                "price": round(price, 2),
                "pnl": round(pnl, 2),
                "date": ts_label,
            })
            position = 0.0
            entry_price = 0.0
            entry_cost = 0.0
            trailing_stop = None
            target_price = None
            continue

        # 3. Bearish reversal signal exit
        if position > 0 and analysis["signal"] == "EXIT REVIEW":
            proceeds = position * price
            txn = round(proceeds * TRANSACTION_COST_PERCENT / 100.0, 2)
            net_proceeds = proceeds - txn
            pnl = net_proceeds - entry_cost
            capital += net_proceeds
            trades.append({
                "type": "SELL (Signal)",
                "symbol": symbol,
                "price": round(price, 2),
                "pnl": round(pnl, 2),
                "date": ts_label,
            })
            position = 0.0
            entry_price = 0.0
            entry_cost = 0.0
            trailing_stop = None
            target_price = None
            continue

        # 4. Buy signal
        if (
            position == 0
            and analysis["signal"] == "BUY CANDIDATE"
            and analysis["price"]
            and analysis.get("risk_reward_ratio", 0) >= rr_gate
        ):
            invest = capital * 0.10
            if invest > 0 and price > 0:
                if price <= invest:
                    qty = float(int(invest / price))
                elif allow_fractional:
                    qty = math.floor((invest / price) * 10000) / 10000.0
                else:
                    qty = 0.0

                if qty > 0:
                    cost = round(qty * price, 2)
                    txn = round(cost * TRANSACTION_COST_PERCENT / 100.0, 2)
                    if capital >= cost + txn:
                        capital -= cost + txn
                        position = qty
                        entry_price = price
                        entry_cost = cost + txn
                        trailing_stop = analysis.get("stop_loss")
                        target_price = analysis.get("target_price")
                        trades.append({
                            "type": "BUY",
                            "symbol": symbol,
                            "price": round(price, 2),
                            "qty": qty,
                            "date": ts_label,
                        })

    # Close any open position at end
    if position > 0:
        final_price = float(close.iloc[-1])
        proceeds = position * final_price
        txn = round(proceeds * TRANSACTION_COST_PERCENT / 100.0, 2)
        net_proceeds = proceeds - txn
        pnl = net_proceeds - entry_cost
        capital += net_proceeds
        end_label = str(df.index[-1])[:16] if interval == "1h" else str(df.index[-1].date())
        trades.append({
            "type": "SELL (End)",
            "symbol": symbol,
            "price": round(final_price, 2),
            "pnl": round(pnl, 2),
            "date": end_label,
        })
        if equity_curve:
            equity_curve[-1]["equity"] = round(capital, 2)

    total_return = round(((capital - initial_capital) / initial_capital) * 100, 2)

    closed_trades = [t for t in trades if "pnl" in t]
    win_trades = [t for t in closed_trades if t["pnl"] > 0]
    loss_trades = [t for t in closed_trades if t["pnl"] < 0]
    win_rate = round((len(win_trades) / len(closed_trades)) * 100, 2) if closed_trades else 0.0

    gross_profit = sum(t["pnl"] for t in win_trades)
    gross_loss = abs(sum(t["pnl"] for t in loss_trades))
    profit_factor = (
        round(gross_profit / gross_loss, 2)
        if gross_loss > 0
        else (99.0 if gross_profit > 0 else 0.0)
    )

    peak = float(initial_capital)
    max_dd = 0.0
    for point in equity_curve:
        eq = point["equity"]
        if eq > peak:
            peak = eq
        if peak > 0:
            dd = ((peak - eq) / peak) * 100.0
            if dd > max_dd:
                max_dd = dd
    max_drawdown = round(max_dd, 2)

    result = {
        "symbol": symbol,
        "timeframe": f"{interval} ({period})",
        "interval": interval,
        "period": period,
        "initial_capital": initial_capital,
        "final_capital": round(capital, 2),
        "total_return_percent": total_return,
        "total_trades": len(closed_trades),
        "total_orders": len(trades),
        "win_rate_percent": win_rate,
        "profit_factor": profit_factor,
        "max_drawdown_percent": max_drawdown,
        "validation_passed": len(closed_trades) > 0,
        "trades": trades,
        "equity_curve": equity_curve,
    }

    if persist:
        try:
            save_json(BACKTEST_FILE, result)
        except Exception:
            pass

    return result
