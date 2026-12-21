import json
import csv
import io
from pathlib import Path
from datetime import datetime
from config import (
    PORTFOLIO_FILE, TRADES_FILE, DAILY_CONTRIBUTION_DEFAULT,
    MAX_RISK_PER_TRADE_PERCENT, MAX_PORTFOLIO_EXPOSURE_PERCENT,
    STOP_LOSS_ATR_MULTIPLIER, TRANSACTION_COST_PERCENT, AUTO_DEBIT_PER_STOCK,
    AUTO_TRADE_ENABLED_DEFAULT
)

def load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, default=str)

class PaperTradingEngine:
    """
    3-Wallet Paper Trading Engine:
    - Cash Wallet: Available cash (auto +₹1000 daily)
    - Invested Wallet: Principal locked in open positions
    - Gains Wallet: Realized + Unrealized profit/loss
    Everything stored in local JSON files. No real money.
    """
    def __init__(self):
        self.portfolio = load_json(PORTFOLIO_FILE, {
            "cash": 0.0,
            "invested": 0.0,
            "gains": 0.0,
            "realized_gains": 0.0,
            "total_deposited": 0.0,
            "daily_contribution": DAILY_CONTRIBUTION_DEFAULT,
            "auto_debit_per_stock": AUTO_DEBIT_PER_STOCK,
            "auto_trade_enabled": AUTO_TRADE_ENABLED_DEFAULT,
            "last_credit_date": None,
            "positions": {},
            "created_at": str(datetime.now())
        })
        self.trades = load_json(TRADES_FILE, [])

    def save(self):
        save_json(PORTFOLIO_FILE, self.portfolio)
        save_json(TRADES_FILE, self.trades)

    # ---------------- Daily Credit ----------------
    def add_daily_contribution(self, amount=None, force_date=None):
        """Add ₹1000 (or custom) once per day to Cash Wallet."""
        if amount is None:
            amount = self.portfolio.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)
        today = (force_date or datetime.now()).strftime("%Y-%m-%d")
        if self.portfolio.get("last_credit_date") == today:
            return 0, "Already credited today"
        self.portfolio["cash"] = round(self.portfolio.get("cash", 0) + amount, 2)
        self.portfolio["total_deposited"] = round(self.portfolio.get("total_deposited", 0) + amount, 2)
        self.portfolio["last_credit_date"] = today
        self.save()
        return amount, f"₹{amount} credited to Cash Wallet"

    def get_wallets(self):
        """Return Cash, Invested, Gains wallet summary."""
        cash = self.portfolio.get("cash", 0.0)
        invested = self.portfolio.get("invested", 0.0)
        gains = self.portfolio.get("gains", 0.0)
        return {
            "cash": round(cash, 2),
            "invested": round(invested, 2),
            "gains": round(gains, 2),
            "total_deposited": round(self.portfolio.get("total_deposited", 0), 2),
            "total_portfolio": round(cash + invested + gains, 2)
        }

    # ---------------- Daily P&L Tracking ----------------
    def get_daily_realized_pnl(self):
        """Sum of realized P&L from SELL trades today."""
        today = datetime.now().strftime("%Y-%m-%d")
        daily_pnl = 0.0
        for t in self.trades:
            if t["type"] == "SELL" and t.get("date", "").startswith(today):
                daily_pnl += t.get("pnl", 0)
        return round(daily_pnl, 2)

    def check_daily_limits(self, daily_loss_limit, daily_profit_target):
        """
        Check if daily loss limit or profit target has been hit.
        Returns: (allowed_to_trade, message)
        """
        daily_pnl = self.get_daily_realized_pnl()
        if daily_loss_limit > 0 and daily_pnl <= -daily_loss_limit:
            return False, f"Daily loss limit reached (₹{daily_pnl:.2f} ≤ -₹{daily_loss_limit:.2f})"
        if daily_profit_target > 0 and daily_pnl >= daily_profit_target:
            return False, f"Daily profit target reached (₹{daily_pnl:.2f} ≥ ₹{daily_profit_target:.2f})"
        return True, f"Daily P&L: ₹{daily_pnl:.2f}"

    # ---------------- Auto Sell Stop-Losses ----------------
    def auto_sell_stop_losses(self, current_prices):
        """
        Auto-sell all open positions whose current price <= stop-loss OR trailing stop.
        Returns list of result dicts.
        """
        results = []
        positions = self.get_open_positions()
        # Collect symbols to sell first to avoid mutating dict during iteration
        symbols_to_sell = []
        for symbol, pos in positions.items():
            price = current_prices.get(symbol)
            sl = pos.get("stop_loss")
            trailing_stop = pos.get("trailing_stop")
            exit_price = max(sl, trailing_stop) if (sl and trailing_stop) else (sl or trailing_stop)
            if price is None or exit_price is None:
                continue
            if price <= exit_price:
                symbols_to_sell.append((symbol, price, exit_price, "trailing_stop" if trailing_stop and price <= trailing_stop else "stop_loss"))

        for symbol, price, exit_price, exit_type in symbols_to_sell:
            ok, msg = self.sell_position(symbol, price=price, reason=f"Auto {exit_type.replace('_', ' ').title()} Hit")
            results.append({
                "symbol": symbol,
                "price": price,
                "exit_price": exit_price,
                "exit_type": exit_type,
                "success": ok,
                "msg": msg
            })
        return results

    # ---------------- Trailing Stop Automation ----------------
    def update_trailing_stops(self, current_prices, atr_multiplier=2.0):
        """
        Auto-update trailing stops as price rises (never move down).
        Uses ATR-based trailing: new_stop = current_price - (ATR * multiplier).
        Returns list of updated positions.
        """
        from core.indicators import calculate_atr
        import pandas as pd

        updated = []
        positions = self.get_open_positions()
        for symbol, pos in positions.items():
            current_price = current_prices.get(symbol)
            if current_price is None:
                continue

            # Fetch recent data to calculate ATR for dynamic trailing
            new_stop = None
            try:
                from core.market_data import fetch_ohlcv
                df = fetch_ohlcv(symbol, period="1mo", interval="1h")
                if df is not None and not df.empty and len(df) >= 20:
                    atr_series = calculate_atr(df['High'], df['Low'], df['Close'], 14)
                    atr_val = float(atr_series.iloc[-1]) if pd.notna(atr_series.iloc[-1]) else None
                    if atr_val and atr_val > 0:
                        new_stop = round(current_price - (atr_val * atr_multiplier), 2)
            except Exception:
                pass

            # Fallback: simple percentage trailing (5% below current price)
            if new_stop is None:
                new_stop = round(current_price * 0.95, 2)

            current_trailing = pos.get("trailing_stop")
            # Only move trailing stop UP, never down
            if current_trailing is None or new_stop > current_trailing:
                pos["trailing_stop"] = new_stop
                updated.append({
                    "symbol": symbol,
                    "old_stop": current_trailing,
                    "new_stop": new_stop,
                    "current_price": current_price
                })

        if updated:
            self.save()
        return updated

    # ---------------- Positions ----------------
    def get_position(self, symbol):
        return self.portfolio.get("positions", {}).get(symbol)

    def get_open_positions(self):
        return self.portfolio.get("positions", {})

    def can_auto_buy(self, price):
        """Check if enough cash for auto debit (₹500 default)."""
        debit = self.portfolio.get("auto_debit_per_stock", AUTO_DEBIT_PER_STOCK)
        if price <= 0:
            return False, 0, 0
        qty = int(debit / price)
        cost = qty * price
        if qty <= 0:
            return False, 0, 0
        if self.portfolio.get("cash", 0) < cost:
            return False, qty, cost
        return True, qty, cost

    def auto_buy(self, symbol, price, stop_loss, reason="Auto Buy - Geopolitics + Technical", notes="", signal_context=None):
        """
        Auto debit ₹500 (configurable) from Cash Wallet and create position.
        Moves amount from Cash -> Invested wallet.
        signal_context: dict with RSI, EMA, MACD, volume, geo score, etc. for auto-decision tracking.
        """
        if not self.portfolio.get("auto_trade_enabled", False):
            return False, "Auto trading is disabled in Settings"

        ok, qty, cost = self.can_auto_buy(price)
        if not ok:
            return False, f"Insufficient cash for ₹{self.portfolio.get('auto_debit_per_stock', AUTO_DEBIT_PER_STOCK)} debit (need ₹{cost}, have ₹{self.portfolio.get('cash', 0)})"

        txn_cost = round(cost * TRANSACTION_COST_PERCENT / 100, 2)
        total_deduction = cost + txn_cost
        if self.portfolio.get("cash", 0) < total_deduction:
            return False, "Insufficient cash including transaction costs"

        # Deduct from Cash Wallet
        self.portfolio["cash"] = round(self.portfolio.get("cash", 0) - total_deduction, 2)
        # Add to Invested Wallet (principal)
        self.portfolio["invested"] = round(self.portfolio.get("invested", 0) + cost, 2)

        positions = self.portfolio.setdefault("positions", {})
        positions[symbol] = {
            "quantity": qty,
            "entry_price": price,
            "current_price": price,
            "stop_loss": stop_loss,
            "trailing_stop": stop_loss,
            "invested_amount": cost,
            "entry_date": str(datetime.now()),
            "reason": reason,
            "notes": notes,
            "signal_context": signal_context or {},
            "status": "OPEN"
        }

        trade_entry = {
            "type": "BUY",
            "symbol": symbol,
            "quantity": qty,
            "price": price,
            "total": cost,
            "txn_cost": txn_cost,
            "date": str(datetime.now()),
            "reason": reason,
            "notes": notes,
            "signal_context": signal_context or {},
            "status": "OPEN"
        }
        self.trades.append(trade_entry)
        self.save()
        return True, f"Auto Buy {qty}×{symbol} @ ₹{price} | Debited ₹{cost} from Cash Wallet"

    def sell_position(self, symbol, price=None, reason="Manual Exit", notes="", exit_context=None):
        """
        Sell a position: Invested -> Cash, calculate realized gain/loss.
        exit_context: dict with exit RSI, MACD, reason for exit, etc.
        """
        positions = self.portfolio.get("positions", {})
        if symbol not in positions:
            return False, "No position to sell"

        pos = positions[symbol]
        if price is None:
            return False, "Exit price required"

        qty = pos["quantity"]
        proceeds = round(qty * price, 2)
        txn_cost = round(proceeds * TRANSACTION_COST_PERCENT / 100, 2)
        net_proceeds = proceeds - txn_cost
        invested = pos.get("invested_amount", qty * pos.get("entry_price", 0))
        realized_pnl = round(net_proceeds - invested, 2)

        # Move from Invested to Cash
        self.portfolio["invested"] = round(self.portfolio.get("invested", 0) - invested, 2)
        self.portfolio["cash"] = round(self.portfolio.get("cash", 0) + net_proceeds, 2)
        # Realized gain goes to Realized Gains wallet (preserved across price updates)
        self.portfolio["realized_gains"] = round(self.portfolio.get("realized_gains", 0) + realized_pnl, 2)

        del positions[symbol]

        self.trades.append({
            "type": "SELL",
            "symbol": symbol,
            "quantity": qty,
            "price": price,
            "total": proceeds,
            "txn_cost": txn_cost,
            "pnl": realized_pnl,
            "date": str(datetime.now()),
            "reason": reason,
            "notes": notes,
            "exit_context": exit_context or {},
            "status": "CLOSED"
        })
        self.save()
        return True, f"Sell {symbol} @ ₹{price} | Realized P&L: ₹{realized_pnl}"

    def update_trade_notes(self, trade_index, notes):
        """Add/update notes on a specific trade by index."""
        if 0 <= trade_index < len(self.trades):
            self.trades[trade_index]["notes"] = notes
            self.save()
            return True, "Notes updated"
        return False, "Trade not found"

    def get_trade_history(self):
        return self.trades

    def get_cash(self):
        return self.portfolio.get("cash", 0)

    def set_auto_trade(self, enabled):
        self.portfolio["auto_trade_enabled"] = bool(enabled)
        self.save()

    # ---------------- EXPORT TO CSV ----------------
    def export_trades_csv(self):
        """Export trade history to CSV string."""
        if not self.trades:
            return "type,symbol,quantity,price,total,txn_cost,pnl,date,reason,notes,status\n"
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "type", "symbol", "quantity", "price", "total", "txn_cost",
            "pnl", "date", "reason", "notes", "status"
        ])
        writer.writeheader()
        for t in self.trades:
            writer.writerow({k: t.get(k, "") for k in writer.fieldnames})
        return output.getvalue()

    def export_positions_csv(self):
        """Export open positions to CSV string."""
        positions = self.get_open_positions()
        if not positions:
            return "symbol,quantity,entry_price,current_price,stop_loss,trailing_stop,invested_amount,current_value,unrealized_pnl,entry_date,reason,status\n"
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "symbol", "quantity", "entry_price", "current_price", "stop_loss",
            "trailing_stop", "invested_amount", "current_value", "unrealized_pnl",
            "entry_date", "reason", "status"
        ])
        writer.writeheader()
        for symbol, pos in positions.items():
            row = {"symbol": symbol}
            row.update(pos)
            writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
        return output.getvalue()

    # ---------------- AUTOMATED ANALYTICS & EFFICIENCY ----------------
    def get_performance_analytics(self):
        """
        Auto-calculate complete performance metrics from all completed trades.
        Returns dict with all efficiency metrics.
        """
        sell_trades = [t for t in self.trades if t["type"] == "SELL"]
        buy_trades = [t for t in self.trades if t["type"] == "BUY"]

        if not sell_trades:
            return {
                "total_trades": 0,
                "completed_trades": 0,
                "open_positions": len(self.get_open_positions()),
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "gross_profit": 0.0,
                "gross_loss": 0.0,
                "net_profit": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "profit_factor": 0.0,
                "max_win": 0.0,
                "max_loss": 0.0,
                "efficiency_score": 0.0,
                "efficiency_grade": "N/A",
                "consecutive_wins": 0,
                "consecutive_losses": 0,
                "max_consecutive_wins": 0,
                "max_consecutive_losses": 0,
                "monthly_pnl": {},
                "symbol_performance": {},
                "recommendation": "No completed trades yet. Run paper trading first."
            }

        pnls = [t.get("pnl", 0) for t in sell_trades]
        winning = [t for t in sell_trades if t.get("pnl", 0) > 0]
        losing = [t for t in sell_trades if t.get("pnl", 0) < 0]
        breakeven = [t for t in sell_trades if t.get("pnl", 0) == 0]

        gross_profit = sum(t.get("pnl", 0) for t in winning)
        gross_loss = abs(sum(t.get("pnl", 0) for t in losing))
        total_pnl = gross_profit - gross_loss

        win_count = len(winning)
        loss_count = len(losing)
        total_count = len(sell_trades)
        win_rate = (win_count / total_count * 100) if total_count > 0 else 0.0

        avg_win = gross_profit / win_count if win_count > 0 else 0.0
        avg_loss = gross_loss / loss_count if loss_count > 0 else 0.0

        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf') if gross_profit > 0 else 0.0

        max_win = max([t.get("pnl", 0) for t in winning]) if winning else 0.0
        max_loss = min([t.get("pnl", 0) for t in losing]) if losing else 0.0

        # Consecutive tracking
        consec_wins = 0
        consec_losses = 0
        max_consec_wins = 0
        max_consec_losses = 0
        for t in sell_trades:
            pnl = t.get("pnl", 0)
            if pnl > 0:
                consec_wins += 1
                consec_losses = 0
                max_consec_wins = max(max_consec_wins, consec_wins)
            elif pnl < 0:
                consec_losses += 1
                consec_wins = 0
                max_consec_losses = max(max_consec_losses, consec_losses)
            else:
                consec_wins = 0
                consec_losses = 0

        # Monthly P&L
        monthly_pnl = {}
        for t in sell_trades:
            d = t.get("date", "")
            if d:
                m = d[:7]
                monthly_pnl[m] = monthly_pnl.get(m, 0) + t.get("pnl", 0)

        # Symbol performance
        sym_perf = {}
        for t in sell_trades:
            s = t.get("symbol", "Unknown")
            p = t.get("pnl", 0)
            if s not in sym_perf:
                sym_perf[s] = {"trades": 0, "wins": 0, "losses": 0, "total_pnl": 0.0}
            sym_perf[s]["trades"] += 1
            sym_perf[s]["total_pnl"] += p
            if p > 0:
                sym_perf[s]["wins"] += 1
            elif p < 0:
                sym_perf[s]["losses"] += 1
        for s in sym_perf:
            s_data = sym_perf[s]
            s_data["win_rate"] = (s_data["wins"] / s_data["trades"] * 100) if s_data["trades"] > 0 else 0.0
            s_data["avg_pnl"] = s_data["total_pnl"] / s_data["trades"] if s_data["trades"] > 0 else 0.0

        # Efficiency Score (0-100)
        score = 0.0
        if total_count > 0:
            score += win_rate * 0.30  # 30% weight on win rate
            score += min(profit_factor / 2.0, 1.0) * 25.0  # 25% weight on profit factor (cap at 2.0)
            score += max(0, 100 - abs(max_loss) / max(abs(total_pnl), 1) * 100) * 0.20  # 20% drawdown safety
            score += max(0, 100 - max_consec_losses * 10) * 0.15  # 15% loss streak penalty
            score += max(0, 100 - len(sell_trades) * 0) * 0.15  # 15% activity bonus capped
            score = round(min(100, max(0, score)), 1)

        if score >= 80:
            grade = "A - Excellent"
            recommendation = "System performing well. Consider small real capital."
        elif score >= 60:
            grade = "B - Good"
            recommendation = "Decent performance. Consider small real capital with tight stops."
        elif score >= 40:
            grade = "C - Average"
            recommendation = "Needs improvement. Continue paper trading."
        elif score >= 20:
            grade = "D - Poor"
            recommendation = "Not ready. Significant strategy issues."
        else:
            grade = "F - Fail"
            recommendation = "Do not trade real money. Strategy needs complete review."

        return {
            "total_trades": total_count,
            "completed_trades": total_count,
            "open_positions": len(self.get_open_positions()),
            "win_rate": round(win_rate, 2),
            "total_pnl": round(total_pnl, 2),
            "gross_profit": round(gross_profit, 2),
            "gross_loss": round(gross_loss, 2),
            "net_profit": round(total_pnl, 2),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "profit_factor": round(profit_factor, 2) if profit_factor != float('inf') else float('inf'),
            "max_win": round(max_win, 2),
            "max_loss": round(max_loss, 2),
            "efficiency_score": score,
            "efficiency_grade": grade,
            "consecutive_wins": consec_wins,
            "consecutive_losses": consec_losses,
            "max_consecutive_wins": max_consec_wins,
            "max_consecutive_losses": max_consec_losses,
            "monthly_pnl": monthly_pnl,
            "symbol_performance": sym_perf,
            "recommendation": recommendation
        }

    def get_decision_log(self):
        """
        Return all trades with full decision context (why each trade was taken).
        """
        trades = self.get_trade_history()
        log = []
        for t in trades:
            entry = {
                "date": t.get("date", ""),
                "type": t.get("type", ""),
                "symbol": t.get("symbol", ""),
                "price": t.get("price", 0),
                "pnl": t.get("pnl", 0),
                "reason": t.get("reason", ""),
                "signal_context": t.get("signal_context", {}),
                "exit_context": t.get("exit_context", {}),
                "notes": t.get("notes", "")
            }
            log.append(entry)
        return log

    def get_auto_scan_summary(self):
        """
        Summary of what the agent did during auto-scans.
        """
        buys = [t for t in self.trades if t["type"] == "BUY"]
        sells = [t for t in self.trades if t["type"] == "SELL"]
        return {
            "total_auto_buys": len(buys),
            "total_auto_sells": len(sells),
            "symbols_traded": list(set(t.get("symbol", "") for t in self.trades)),
            "most_traded_symbol": max(
                [t.get("symbol", "") for t in self.trades],
                key=lambda x: sum(1 for t in self.trades if t.get("symbol") == x)
            ) if self.trades else None
        }

    def update_position_prices(self, current_prices):
        """Update current prices and calculate gains for all positions."""
        positions = self.portfolio.get("positions", {})
        total_invested = 0.0
        total_current = 0.0
        for symbol, pos in positions.items():
            price = current_prices.get(symbol, pos.get("entry_price", 0))
            pos["current_price"] = round(price, 2)
            invested = pos.get("invested_amount", pos["quantity"] * pos.get("entry_price", 0))
            current_val = pos["quantity"] * price
            pos["current_value"] = round(current_val, 2)
            pos["unrealized_pnl"] = round(current_val - invested, 2)
            # Carry trailing stop forward (never move down, only updates if not set)
            if pos["trailing_stop"] is None and pos["stop_loss"] is not None:
                pos["trailing_stop"] = pos["stop_loss"]
            total_invested += invested
            total_current += current_val
        self.portfolio["invested"] = round(total_invested, 2)
        # Gains wallet = realized gains (preserved) + current unrealized on open positions
        unrealized = round(total_current - total_invested, 2)
        self.portfolio["gains"] = round(self.portfolio.get("realized_gains", 0) + unrealized, 2)
        self.save()

    def sell_position(self, symbol, price=None, reason="Manual Exit", notes=""):
        """Sell a position: Invested -> Cash, calculate realized gain/loss."""
        positions = self.portfolio.get("positions", {})
        if symbol not in positions:
            return False, "No position to sell"

        pos = positions[symbol]
        if price is None:
            return False, "Exit price required"

        qty = pos["quantity"]
        proceeds = round(qty * price, 2)
        txn_cost = round(proceeds * TRANSACTION_COST_PERCENT / 100, 2)
        net_proceeds = proceeds - txn_cost
        invested = pos.get("invested_amount", qty * pos.get("entry_price", 0))
        realized_pnl = round(net_proceeds - invested, 2)

        # Move from Invested to Cash
        self.portfolio["invested"] = round(self.portfolio.get("invested", 0) - invested, 2)
        self.portfolio["cash"] = round(self.portfolio.get("cash", 0) + net_proceeds, 2)
        # Realized gain goes to Realized Gains wallet (preserved across price updates)
        self.portfolio["realized_gains"] = round(self.portfolio.get("realized_gains", 0) + realized_pnl, 2)

        del positions[symbol]

        self.trades.append({
            "type": "SELL",
            "symbol": symbol,
            "quantity": qty,
            "price": price,
            "total": proceeds,
            "txn_cost": txn_cost,
            "pnl": realized_pnl,
            "date": str(datetime.now()),
            "reason": reason,
            "notes": notes,
            "status": "CLOSED"
        })
        self.save()
        return True, f"Sell {symbol} @ ₹{price} | Realized P&L: ₹{realized_pnl}"

    def update_trade_notes(self, trade_index, notes):
        """Add/update notes on a specific trade by index."""
        if 0 <= trade_index < len(self.trades):
            self.trades[trade_index]["notes"] = notes
            self.save()
            return True, "Notes updated"
        return False, "Trade not found"

    def get_trade_history(self):
        return self.trades

    def get_cash(self):
        return self.portfolio.get("cash", 0)

    def set_auto_trade(self, enabled):
        self.portfolio["auto_trade_enabled"] = bool(enabled)
        self.save()

    # ---------------- Export to CSV ----------------
    def export_trades_csv(self):
        """Export trade history to CSV string."""
        if not self.trades:
            return "type,symbol,quantity,price,total,txn_cost,pnl,date,reason,notes,status\n"
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "type", "symbol", "quantity", "price", "total", "txn_cost",
            "pnl", "date", "reason", "notes", "status"
        ])
        writer.writeheader()
        for t in self.trades:
            writer.writerow({k: t.get(k, "") for k in writer.fieldnames})
        return output.getvalue()

    def export_positions_csv(self):
        """Export open positions to CSV string."""
        positions = self.get_open_positions()
        if not positions:
            return "symbol,quantity,entry_price,current_price,stop_loss,trailing_stop,invested_amount,current_value,unrealized_pnl,entry_date,reason,status\n"
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "symbol", "quantity", "entry_price", "current_price", "stop_loss",
            "trailing_stop", "invested_amount", "current_value", "unrealized_pnl",
            "entry_date", "reason", "status"
        ])
        writer.writeheader()
        for symbol, pos in positions.items():
            row = {"symbol": symbol}
            row.update(pos)
            writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
        return output.getvalue()

    # ---------------- Analytics & Journaling ----------------
    def get_sell_trades(self):
        """Get all completed sell trades with full details."""
        return [t for t in self.trades if t["type"] == "SELL"]

    def get_buy_trades(self):
        """Get all buy trades."""
        return [t for t in self.trades if t["type"] == "BUY"]

    def get_open_positions_detail(self):
        """Get open positions with current unrealized P&L."""
        return self.get_open_positions()

    def get_performance_stats(self):
        """Calculate comprehensive performance statistics."""
        sell_trades = self.get_sell_trades()
        if not sell_trades:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "gross_profit": 0.0,
                "gross_loss": 0.0,
                "net_profit": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "profit_factor": 0.0,
                "max_win": 0.0,
                "max_loss": 0.0,
                "consecutive_wins": 0,
                "consecutive_losses": 0,
                "max_consecutive_wins": 0,
                "max_consecutive_losses": 0,
                "avg_hold_days": 0.0,
                "monthly_pnl": {},
                "symbol_performance": {},
                "category_performance": {},
            }

        pnls = [t.get("pnl", 0) for t in sell_trades]
        winning_trades = [t for t in sell_trades if t.get("pnl", 0) > 0]
        losing_trades = [t for t in sell_trades if t.get("pnl", 0) < 0]
        breakeven_trades = [t for t in sell_trades if t.get("pnl", 0) == 0]

        gross_profit = sum(t.get("pnl", 0) for t in winning_trades)
        gross_loss = abs(sum(t.get("pnl", 0) for t in losing_trades))
        total_pnl = gross_profit - gross_loss

        win_count = len(winning_trades)
        loss_count = len(losing_trades)
        total_count = len(sell_trades)
        win_rate = (win_count / total_count * 100) if total_count > 0 else 0.0

        avg_win = gross_profit / win_count if win_count > 0 else 0.0
        avg_loss = gross_loss / loss_count if loss_count > 0 else 0.0

        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf') if gross_profit > 0 else 0.0

        max_win = max([t.get("pnl", 0) for t in winning_trades]) if winning_trades else 0.0
        max_loss = min([t.get("pnl", 0) for t in losing_trades]) if losing_trades else 0.0

        # Consecutive wins/losses
        consecutive_wins = 0
        consecutive_losses = 0
        max_consecutive_wins = 0
        max_consecutive_losses = 0

        for t in sell_trades:
            pnl = t.get("pnl", 0)
            if pnl > 0:
                consecutive_wins += 1
                consecutive_losses = 0
                max_consecutive_wins = max(max_consecutive_wins, consecutive_wins)
            elif pnl < 0:
                consecutive_losses += 1
                consecutive_wins = 0
                max_consecutive_losses = max(max_consecutive_losses, consecutive_losses)
            else:
                consecutive_wins = 0
                consecutive_losses = 0

        # Monthly P&L
        monthly_pnl = {}
        for t in sell_trades:
            date_str = t.get("date", "")
            if date_str:
                month_key = date_str[:7]  # YYYY-MM
                monthly_pnl[month_key] = monthly_pnl.get(month_key, 0) + t.get("pnl", 0)

        # Symbol performance
        symbol_performance = {}
        for t in sell_trades:
            sym = t.get("symbol", "Unknown")
            pnl = t.get("pnl", 0)
            if sym not in symbol_performance:
                symbol_performance[sym] = {"trades": 0, "wins": 0, "losses": 0, "total_pnl": 0.0}
            symbol_performance[sym]["trades"] += 1
            symbol_performance[sym]["total_pnl"] += pnl
            if pnl > 0:
                symbol_performance[sym]["wins"] += 1
            elif pnl < 0:
                symbol_performance[sym]["losses"] += 1

        # Calculate win rate for each symbol
        for sym in symbol_performance:
            s = symbol_performance[sym]
            s["win_rate"] = (s["wins"] / s["trades"] * 100) if s["trades"] > 0 else 0.0
            s["avg_pnl"] = s["total_pnl"] / s["trades"] if s["trades"] > 0 else 0.0

        return {
            "total_trades": total_count,
            "winning_trades": win_count,
            "losing_trades": loss_count,
            "breakeven_trades": len(breakeven_trades),
            "win_rate": round(win_rate, 2),
            "total_pnl": round(total_pnl, 2),
            "gross_profit": round(gross_profit, 2),
            "gross_loss": round(gross_loss, 2),
            "net_profit": round(total_pnl, 2),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "profit_factor": round(profit_factor, 2) if profit_factor != float('inf') else float('inf'),
            "max_win": round(max_win, 2),
            "max_loss": round(max_loss, 2),
            "consecutive_wins": consecutive_wins,
            "consecutive_losses": consecutive_losses,
            "max_consecutive_wins": max_consecutive_wins,
            "max_consecutive_losses": max_consecutive_losses,
            "avg_hold_days": 0.0,  # Placeholder - would need entry/exit dates
            "monthly_pnl": monthly_pnl,
            "symbol_performance": symbol_performance,
        }

    def get_trade_journal(self):
        """Get all trades formatted for journaling display."""
        trades = self.get_trade_history()
        journal = []
        for t in trades:
            journal.append({
                "date": t.get("date", ""),
                "type": t.get("type", ""),
                "symbol": t.get("symbol", ""),
                "quantity": t.get("quantity", 0),
                "price": t.get("price", 0),
                "total": t.get("total", 0),
                "pnl": t.get("pnl", 0),
                "reason": t.get("reason", ""),
                "notes": t.get("notes", ""),
                "status": t.get("status", ""),
            })
        return journal

    def update_trade_notes_by_symbol_date(self, symbol, date, notes):
        """Update notes for a specific trade by symbol and date."""
        for t in self.trades:
            if t.get("symbol") == symbol and t.get("date", "").startswith(date):
                t["notes"] = notes
                self.save()
                return True, "Notes updated"
        return False, "Trade not found"