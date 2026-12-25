import csv
import io
import math
from datetime import datetime

import pandas as pd

import config
from config import (
    ALLOW_FRACTIONAL_PAPER_DEFAULT,
    AUTO_DEBIT_PER_STOCK,
    AUTO_TRADE_ENABLED_DEFAULT,
    DAILY_CONTRIBUTION_DEFAULT,
    IST,
    MAX_PORTFOLIO_EXPOSURE_PERCENT,
    PORTFOLIO_FILE,
    SETTINGS_FILE,
    TRADES_FILE,
    TRANSACTION_COST_PERCENT,
)
from core.app_helpers import DATA_LOCK, load_json, load_settings, save_json
from core.database import (
    ensure_sqlite_ledger,
    load_portfolio_db,
    load_trades_db,
    replace_trades_db,
    save_portfolio_db,
)
from core.market_data import get_symbol_market, is_nse_eod_window
from core.risk_manager import check_exposure


class PaperTradingEngine:
    """
    3-Wallet Paper Trading Engine:
    - Cash Wallet: Available cash (auto +₹1000 daily)
    - Invested Wallet: Principal locked in open positions
    - Gains Wallet: Realized + Unrealized profit/loss
    Everything stored in local JSON files with thread-safe atomic writes.
    """

    def __init__(self):
        self._lock = DATA_LOCK
        self.reload()

    def _default_portfolio(self):
        return {
            "schema_version": 1,
            "cash": 0.0,
            "invested": 0.0,
            "gains": 0.0,
            "realized_gains": 0.0,
            "unrealized_gains": 0.0,
            "total_deposited": 0.0,
            "daily_contribution": DAILY_CONTRIBUTION_DEFAULT,
            "auto_debit_per_stock": AUTO_DEBIT_PER_STOCK,
            "auto_trade_enabled": AUTO_TRADE_ENABLED_DEFAULT,
            "last_credit_date": None,
            "positions": {},
            "created_at": str(datetime.now()),
        }

    def reload(self):
        """Reload portfolio and trades safely from SQLite (auto-created if missing) or JSON files."""
        with self._lock:
            ensure_sqlite_ledger()
            loaded = load_portfolio_db()
            trades = load_trades_db()

            if not isinstance(loaded, dict):
                loaded = load_json(PORTFOLIO_FILE, self._default_portfolio())
            if not isinstance(loaded, dict):
                loaded = self._default_portfolio()
            loaded.setdefault("schema_version", 1)
            loaded.setdefault("positions", {})
            loaded.setdefault("realized_gains", 0.0)
            loaded.setdefault("unrealized_gains", 0.0)
            self.portfolio = loaded

            if trades is None:
                trades = load_json(TRADES_FILE, [])
            self.trades = trades if isinstance(trades, list) else []

            if load_portfolio_db() is None:
                save_portfolio_db(self.portfolio)

    def save(self):
        """Persist portfolio and trades atomically to SQLite ACID ledger and JSON mirrors."""
        with self._lock:
            save_json(PORTFOLIO_FILE, self.portfolio)
            save_json(TRADES_FILE, self.trades)
            save_portfolio_db(self.portfolio)
            replace_trades_db(self.trades)

    # ---------------- Daily Credit ----------------
    def add_daily_contribution(self, amount=None, force_date=None):
        """Add ₹1000 (or custom) once per day to Cash Wallet."""
        with self._lock:
            if amount is None:
                amount = self.portfolio.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)
            today = (force_date or datetime.now()).strftime("%Y-%m-%d")
            if self.portfolio.get("last_credit_date") == today:
                return 0, "Already credited today"
            self.portfolio["cash"] = round(self.portfolio.get("cash", 0) + float(amount), 2)
            self.portfolio["total_deposited"] = round(
                self.portfolio.get("total_deposited", 0) + float(amount), 2
            )
            self.portfolio["last_credit_date"] = today
            self.save()
            return float(amount), f"₹{amount} credited to Cash Wallet"

    def _compute_unrealized_pnl(self):
        positions = self.portfolio.get("positions", {})
        total = 0.0
        for pos in positions.values():
            qty = pos.get("quantity", 0)
            entry = pos.get("entry_price", 0)
            curr = pos.get("current_price", entry)
            invested = pos.get("invested_amount", qty * entry)
            total += pos.get("unrealized_pnl", (qty * curr) - invested)
        return round(total, 2)

    def get_wallets(self):
        """Return Cash, Invested, Gains, and Net Portfolio summary."""
        with self._lock:
            cash = round(self.portfolio.get("cash", 0.0), 2)
            invested = round(self.portfolio.get("invested", 0.0), 2)
            realized = round(self.portfolio.get("realized_gains", 0.0), 2)
            unrealized = self._compute_unrealized_pnl()
            gains = round(realized + unrealized, 2)
            # Net portfolio value = cash + invested principal + unrealized P&L
            # (realized gains are already reflected in cash).
            total_portfolio = round(cash + invested + unrealized, 2)
            return {
                "cash": cash,
                "invested": invested,
                "gains": gains,
                "realized_gains": realized,
                "unrealized_gains": unrealized,
                "total_deposited": round(self.portfolio.get("total_deposited", 0.0), 2),
                "total_portfolio": total_portfolio,
            }

    # ---------------- Daily P&L Tracking ----------------
    def get_daily_realized_pnl(self):
        """Sum of realized P&L from SELL trades today."""
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            daily_pnl = sum(
                t.get("pnl", 0)
                for t in self.trades
                if t.get("type") == "SELL" and str(t.get("date", "")).startswith(today)
            )
            return round(daily_pnl, 2)

    def check_daily_limits(self, daily_loss_limit, daily_profit_target):
        """Check if daily loss limit or profit target has been hit."""
        daily_pnl = self.get_daily_realized_pnl()
        if daily_loss_limit > 0 and daily_pnl <= -daily_loss_limit:
            return False, f"Daily loss limit reached (₹{daily_pnl:.2f} ≤ -₹{daily_loss_limit:.2f})"
        if daily_profit_target > 0 and daily_pnl >= daily_profit_target:
            return False, f"Daily profit target reached (₹{daily_pnl:.2f} ≥ ₹{daily_profit_target:.2f})"
        return True, f"Daily P&L: ₹{daily_pnl:.2f}"

    # ---------------- Auto Sell Stop-Losses ----------------
    def auto_sell_stop_losses(self, current_prices):
        """Auto-sell all open positions whose current price <= stop-loss OR trailing stop."""
        with self._lock:
            results = []
            positions = self.get_open_positions()
            symbols_to_sell = []
            for symbol, pos in positions.items():
                price = current_prices.get(symbol)
                sl = pos.get("stop_loss")
                trailing_stop = pos.get("trailing_stop")
                exit_price = (
                    max(sl, trailing_stop)
                    if (sl is not None and trailing_stop is not None)
                    else (sl if sl is not None else trailing_stop)
                )
                if price is None or exit_price is None:
                    continue
                if price <= exit_price:
                    exit_type = (
                        "trailing_stop"
                        if trailing_stop is not None and price <= trailing_stop
                        else "stop_loss"
                    )
                    symbols_to_sell.append((symbol, price, exit_price, exit_type))

            for symbol, price, exit_price, exit_type in symbols_to_sell:
                ok, msg = self.sell_position(
                    symbol,
                    price=price,
                    reason=f"Auto {exit_type.replace('_', ' ').title()} Hit",
                    exit_context={"exit_trigger": exit_type, "trigger_level": exit_price},
                )
                results.append({
                    "symbol": symbol,
                    "price": price,
                    "exit_price": exit_price,
                    "exit_type": exit_type,
                    "success": ok,
                    "msg": msg,
                })
            return results

    def auto_take_profits_and_exits(
        self,
        current_prices,
        signal_by_symbol=None,
        take_profit_pct=3.0,
        enable_take_profit=True,
        enable_signal_exit=True,
        enable_eod_profit_lock=True,
        enable_partial_profit=True,
        now=None,
        scan_id="",
    ):
        """
        Autonomously realize profits or exit bearish reversals:
          1. Target Price / Take-Profit % Hit (full exit if net profitable)
          2. Partial Profit Booking (50% at +1.5R + move stop-loss to breakeven)
          3. Bearish Reversal (EXIT REVIEW signal)
          4. NSE EOD Profit Lock (15:05-15:28 IST): bank profitable NSE positions before close
        """
        with self._lock:
            results = []
            positions = self.get_open_positions()
            signal_by_symbol = signal_by_symbol or {}
            eod_active = enable_eod_profit_lock and is_nse_eod_window(now=now)
            actions = []

            for symbol, pos in positions.items():
                price = current_prices.get(symbol)
                if price is None or price <= 0:
                    continue

                entry_price = float(pos.get("entry_price", 0) or 0)
                qty = float(pos.get("quantity", 0) or 0)
                invested = float(pos.get("invested_amount", qty * entry_price) or 0)
                if entry_price <= 0 or qty <= 0:
                    continue

                gross_val = qty * price
                est_txn = gross_val * TRANSACTION_COST_PERCENT / 100.0
                est_net_pnl = gross_val - est_txn - invested
                pct_gain = ((price - entry_price) / entry_price) * 100.0
                target_price = pos.get("target_price")
                stop_loss = pos.get("stop_loss")
                sig = (signal_by_symbol.get(symbol) or {}).get("signal")

                exit_type = None
                reason = None
                is_partial = False

                if enable_take_profit and est_net_pnl > 0:
                    if (target_price is not None and price >= float(target_price)) or (
                        take_profit_pct > 0 and pct_gain >= float(take_profit_pct)
                    ):
                        exit_type = "take_profit"
                        reason = f"Auto Take-Profit Target Hit (+{pct_gain:.2f}%)"

                if (
                    exit_type is None
                    and enable_partial_profit
                    and not pos.get("partial_booked")
                    and est_net_pnl > 0
                    and stop_loss is not None
                    and float(stop_loss) < entry_price
                ):
                    risk_per_unit = entry_price - float(stop_loss)
                    r15_level = entry_price + 1.5 * risk_per_unit
                    if price >= r15_level:
                        exit_type = "partial_profit"
                        reason = f"Auto Partial Profit 1.5R (+{pct_gain:.2f}%)"
                        is_partial = True

                if exit_type is None and enable_signal_exit and sig == "EXIT REVIEW":
                    exit_type = "signal_exit"
                    reason = "Auto Exit Review (Bearish Reversal)"

                if (
                    exit_type is None
                    and eod_active
                    and get_symbol_market(symbol) == "NSE"
                    and est_net_pnl > max(1.0, invested * 0.002)
                ):
                    exit_type = "eod_profit_lock"
                    reason = f"Auto EOD Profit Lock (+{pct_gain:.2f}%)"

                if exit_type:
                    actions.append((symbol, price, exit_type, reason, round(est_net_pnl, 2), is_partial))

            for symbol, price, exit_type, reason, est_pnl, is_partial in actions:
                sig_info = signal_by_symbol.get(symbol) or {}
                ctx = {
                    "exit_trigger": exit_type,
                    "signal": sig_info.get("signal"),
                    "score": sig_info.get("score"),
                    "rsi": sig_info.get("rsi"),
                }
                if is_partial:
                    ok, msg = self.sell_partial_position(
                        symbol,
                        fraction=0.5,
                        price=price,
                        reason=reason,
                        exit_context=ctx,
                        scan_id=scan_id,
                    )
                else:
                    ok, msg = self.sell_position(
                        symbol,
                        price=price,
                        reason=reason,
                        exit_context=ctx,
                        scan_id=scan_id,
                    )
                results.append({
                    "symbol": symbol,
                    "price": price,
                    "exit_type": exit_type,
                    "estimated_pnl": est_pnl,
                    "success": ok,
                    "msg": msg,
                })
            return results

    # ---------------- Trailing Stop Automation ----------------
    def update_trailing_stops(self, current_prices, atr_multiplier=2.0):
        """
        Auto-update trailing stops as price rises (never move down).
        Uses ATR-based trailing: new_stop = current_price - (ATR * multiplier).
        """
        from core.indicators import calculate_atr

        with self._lock:
            updated = []
            positions = self.get_open_positions()
            for symbol, pos in positions.items():
                current_price = current_prices.get(symbol)
                if current_price is None:
                    continue

                new_stop = None
                try:
                    from core.market_data import fetch_ohlcv

                    df = fetch_ohlcv(symbol, period="1mo", interval="1h")
                    if df is not None and not df.empty and len(df) >= 20:
                        atr_series = calculate_atr(df["High"], df["Low"], df["Close"], 14)
                        atr_val = float(atr_series.iloc[-1]) if pd.notna(atr_series.iloc[-1]) else None
                        if atr_val and atr_val > 0:
                            new_stop = round(current_price - (atr_val * atr_multiplier), 2)
                except Exception:
                    pass

                if new_stop is None:
                    new_stop = round(current_price * 0.95, 2)

                current_trailing = pos.get("trailing_stop")
                if current_trailing is None or new_stop > current_trailing:
                    pos["trailing_stop"] = new_stop
                    updated.append({
                        "symbol": symbol,
                        "old_stop": current_trailing,
                        "new_stop": new_stop,
                        "current_price": current_price,
                    })

            if updated:
                self.save()
            return updated

    # ---------------- Positions ----------------
    def get_position(self, symbol):
        with self._lock:
            return self.portfolio.get("positions", {}).get(symbol)

    def get_open_positions(self):
        with self._lock:
            return self.portfolio.get("positions", {})

    def _effective_auto_debit(self, debit_override=None):
        if debit_override is not None:
            return float(debit_override)
        if SETTINGS_FILE.exists():
            settings = load_settings()
            if settings.get("auto_debit") is not None:
                return float(settings["auto_debit"])
        return float(self.portfolio.get("auto_debit_per_stock", AUTO_DEBIT_PER_STOCK))

    def _allow_fractional_paper(self, allow_fractional=None):
        if allow_fractional is not None:
            return bool(allow_fractional)
        if SETTINGS_FILE.exists():
            return bool(load_settings().get("allow_fractional_paper", ALLOW_FRACTIONAL_PAPER_DEFAULT))
        return ALLOW_FRACTIONAL_PAPER_DEFAULT

    def can_auto_buy(self, price, debit_override=None, allow_fractional=None):
        """Check if enough cash for auto debit; supports fractional paper qty when price > debit."""
        with self._lock:
            debit = self._effective_auto_debit(debit_override)
            if price is None or price <= 0 or debit <= 0:
                return False, 0, 0.0

            if price <= debit:
                qty = int(debit / price)
                cost = round(qty * price, 2)
            elif self._allow_fractional_paper(allow_fractional):
                qty = math.floor((debit / price) * 10000) / 10000.0
                cost = round(qty * price, 2)
            else:
                return False, 0, 0.0

            if qty <= 0 or cost <= 0:
                return False, 0, 0.0
            if self.portfolio.get("cash", 0.0) < cost:
                return False, qty, cost
            return True, qty, cost

    def auto_buy(
        self,
        symbol,
        price,
        stop_loss,
        reason="Auto Buy - Geopolitics + Technical",
        notes="",
        signal_context=None,
        debit_override=None,
        allow_add=False,
        allow_fractional=None,
        enforce_exposure=False,
        target_price=None,
        signal_id=None,
        scan_id="",
    ):
        """
        Auto debit from Cash Wallet and create an open paper position.
        Moves amount from Cash -> Invested wallet.
        """
        with self._lock:
            if not self.portfolio.get("auto_trade_enabled", False):
                return False, "Auto trading is disabled in Settings"

            positions = self.portfolio.setdefault("positions", {})
            if symbol in positions and not allow_add:
                return False, f"Position already open for {symbol}"

            ok, qty, cost = self.can_auto_buy(
                price, debit_override=debit_override, allow_fractional=allow_fractional
            )
            debit = self._effective_auto_debit(debit_override)
            if not ok:
                return (
                    False,
                    f"Insufficient cash for ₹{debit} debit (need ₹{cost}, have ₹{self.portfolio.get('cash', 0)})",
                )

            if enforce_exposure:
                wallets = self.get_wallets()
                existing_val = 0.0
                if symbol in positions:
                    existing_val = positions[symbol].get("invested_amount", 0.0)
                max_pct = float(load_settings().get("max_portfolio_exposure", MAX_PORTFOLIO_EXPOSURE_PERCENT))
                exp_ok, exp_pct = check_exposure(
                    existing_val, cost, wallets["total_portfolio"], max_percent=max_pct
                )
                if not exp_ok:
                    return False, f"Exposure limit exceeded ({exp_pct:.1f}% > {max_pct:.1f}%)"

            txn_cost = round(cost * TRANSACTION_COST_PERCENT / 100, 2)
            total_deduction = round(cost + txn_cost, 2)
            if self.portfolio.get("cash", 0.0) < total_deduction:
                return False, "Insufficient cash including transaction costs"

            self.portfolio["cash"] = round(self.portfolio.get("cash", 0.0) - total_deduction, 2)
            self.portfolio["invested"] = round(self.portfolio.get("invested", 0.0) + cost, 2)

            signal_id = signal_id or f"BUY_{symbol}_{int(datetime.now(IST).timestamp())}"
            if symbol in positions and allow_add:
                existing = positions[symbol]
                new_qty = round(existing["quantity"] + qty, 4)
                new_cost = round(existing.get("invested_amount", 0.0) + cost, 2)
                avg_entry = round(new_cost / new_qty, 2) if new_qty > 0 else price
                existing["quantity"] = new_qty
                existing["entry_price"] = avg_entry
                existing["current_price"] = round(price, 2)
                existing["invested_amount"] = new_cost
                existing["stop_loss"] = max(existing.get("stop_loss") or 0, stop_loss or 0) or stop_loss
                existing["trailing_stop"] = max(existing.get("trailing_stop") or 0, stop_loss or 0) or stop_loss
                if target_price is not None:
                    existing["target_price"] = target_price
                if scan_id:
                    existing["scan_id"] = scan_id
            else:
                positions[symbol] = {
                    "quantity": qty,
                    "entry_price": round(price, 2),
                    "current_price": round(price, 2),
                    "stop_loss": stop_loss,
                    "trailing_stop": stop_loss,
                    "target_price": target_price,
                    "invested_amount": cost,
                    "current_value": cost,
                    "unrealized_pnl": 0.0,
                    "entry_date": str(datetime.now(IST)),
                    "reason": reason,
                    "notes": notes,
                    "signal_context": signal_context or {},
                    "status": "OPEN",
                    "signal_id": signal_id,
                    "scan_id": scan_id,
                    "partial_booked": False,
                }

            trade_entry = {
                "type": "BUY",
                "symbol": symbol,
                "quantity": qty,
                "price": round(price, 2),
                "total": cost,
                "txn_cost": txn_cost,
                "date": str(datetime.now(IST)),
                "reason": reason,
                "notes": notes,
                "signal_context": signal_context or {},
                "status": "OPEN",
                "signal_id": signal_id,
                "scan_id": scan_id,
            }
            self.trades.append(trade_entry)
            self.save()
            return True, f"Auto Buy {qty}×{symbol} @ ₹{price} | Debited ₹{cost} from Cash Wallet"

    def sell_partial_position(
        self,
        symbol,
        fraction=0.5,
        price=None,
        reason="Auto Partial Profit",
        notes="",
        exit_context=None,
        scan_id="",
    ):
        """Book partial profit (default 50%) and raise remaining stop-loss to breakeven."""
        with self._lock:
            positions = self.portfolio.get("positions", {})
            if symbol not in positions:
                return False, "No position for partial exit"
            pos = positions[symbol]
            if price is None or price <= 0:
                return False, "Exit price required"

            qty = float(pos["quantity"])
            if qty >= 2 and float(qty).is_integer():
                sell_qty = float(int(qty * fraction))
            elif self._allow_fractional_paper(None):
                sell_qty = math.floor((qty * fraction) * 10000) / 10000.0
            else:
                return False, "Position quantity too small for partial exit"

            if sell_qty <= 0 or sell_qty >= qty:
                return False, "Invalid partial quantity"

            invested = float(pos.get("invested_amount", qty * pos.get("entry_price", 0)))
            sold_invested = round(invested * (sell_qty / qty), 2)
            remaining_invested = round(invested - sold_invested, 2)
            remaining_qty = round(qty - sell_qty, 4)
            if remaining_qty.is_integer():
                remaining_qty = int(remaining_qty)

            proceeds = round(sell_qty * price, 2)
            txn_cost = round(proceeds * TRANSACTION_COST_PERCENT / 100, 2)
            net_proceeds = round(proceeds - txn_cost, 2)
            realized_pnl = round(net_proceeds - sold_invested, 2)

            self.portfolio["invested"] = max(
                0.0, round(self.portfolio.get("invested", 0.0) - sold_invested, 2)
            )
            self.portfolio["cash"] = round(self.portfolio.get("cash", 0.0) + net_proceeds, 2)
            self.portfolio["realized_gains"] = round(
                self.portfolio.get("realized_gains", 0.0) + realized_pnl, 2
            )

            entry_price = float(pos.get("entry_price", price))
            pos["quantity"] = remaining_qty
            pos["invested_amount"] = remaining_invested
            pos["current_price"] = round(price, 2)
            pos["current_value"] = round(remaining_qty * price, 2)
            pos["unrealized_pnl"] = round(pos["current_value"] - remaining_invested, 2)
            pos["partial_booked"] = True
            pos["stop_loss"] = max(float(pos.get("stop_loss") or 0), entry_price)
            pos["trailing_stop"] = max(float(pos.get("trailing_stop") or 0), entry_price)

            remaining_unrealized = self._compute_unrealized_pnl()
            self.portfolio["unrealized_gains"] = remaining_unrealized
            self.portfolio["gains"] = round(
                self.portfolio["realized_gains"] + remaining_unrealized, 2
            )

            self.trades.append({
                "type": "SELL",
                "symbol": symbol,
                "quantity": sell_qty,
                "price": round(price, 2),
                "total": proceeds,
                "txn_cost": txn_cost,
                "pnl": realized_pnl,
                "date": str(datetime.now(IST)),
                "reason": reason,
                "notes": notes,
                "exit_context": exit_context or {},
                "status": "PARTIAL",
                "signal_id": pos.get("signal_id", ""),
                "scan_id": scan_id or pos.get("scan_id", ""),
            })
            self.save()
            return True, f"Partial Sell {sell_qty}×{symbol} @ ₹{price} | Realized: ₹{realized_pnl} (SL → Breakeven)"

    def sell_position(self, symbol, price=None, reason="Manual Exit", notes="", exit_context=None, scan_id=""):
        """Sell a position: Invested -> Cash, calculate realized gain/loss and refresh gains."""
        with self._lock:
            positions = self.portfolio.get("positions", {})
            if symbol not in positions:
                return False, "No position to sell"

            pos = positions[symbol]
            if price is None:
                return False, "Exit price required"

            qty = pos["quantity"]
            proceeds = round(qty * price, 2)
            txn_cost = round(proceeds * TRANSACTION_COST_PERCENT / 100, 2)
            net_proceeds = round(proceeds - txn_cost, 2)
            invested = pos.get("invested_amount", qty * pos.get("entry_price", 0))
            realized_pnl = round(net_proceeds - invested, 2)

            self.portfolio["invested"] = max(
                0.0, round(self.portfolio.get("invested", 0.0) - invested, 2)
            )
            self.portfolio["cash"] = round(self.portfolio.get("cash", 0.0) + net_proceeds, 2)
            self.portfolio["realized_gains"] = round(
                self.portfolio.get("realized_gains", 0.0) + realized_pnl, 2
            )

            del positions[symbol]

            remaining_unrealized = self._compute_unrealized_pnl()
            self.portfolio["unrealized_gains"] = remaining_unrealized
            self.portfolio["gains"] = round(
                self.portfolio["realized_gains"] + remaining_unrealized, 2
            )

            self.trades.append({
                "type": "SELL",
                "symbol": symbol,
                "quantity": qty,
                "price": round(price, 2),
                "total": proceeds,
                "txn_cost": txn_cost,
                "pnl": realized_pnl,
                "date": str(datetime.now(IST)),
                "reason": reason,
                "notes": notes,
                "exit_context": exit_context or {},
                "status": "CLOSED",
                "signal_id": pos.get("signal_id", ""),
                "scan_id": scan_id or pos.get("scan_id", ""),
            })
            self.save()
            return True, f"Sell {symbol} @ ₹{price} | Realized P&L: ₹{realized_pnl}"

    def update_trade_notes(self, trade_index, notes):
        """Add/update notes on a specific trade by index."""
        with self._lock:
            if 0 <= trade_index < len(self.trades):
                self.trades[trade_index]["notes"] = notes
                self.save()
                return True, "Notes updated"
            return False, "Trade not found"

    def get_trade_history(self):
        with self._lock:
            return list(self.trades)

    def get_cash(self):
        with self._lock:
            return self.portfolio.get("cash", 0.0)

    def set_auto_trade(self, enabled):
        with self._lock:
            self.portfolio["auto_trade_enabled"] = bool(enabled)
            self.save()

    def set_auto_debit(self, amount):
        with self._lock:
            self.portfolio["auto_debit_per_stock"] = float(amount)
            self.save()

    def update_position_prices(self, current_prices):
        """Update current prices and calculate unrealized/total gains for all positions."""
        with self._lock:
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
                if pos.get("trailing_stop") is None and pos.get("stop_loss") is not None:
                    pos["trailing_stop"] = pos["stop_loss"]
                total_invested += invested
                total_current += current_val

            self.portfolio["invested"] = round(total_invested, 2)
            unrealized = round(total_current - total_invested, 2)
            self.portfolio["unrealized_gains"] = unrealized
            self.portfolio["gains"] = round(
                self.portfolio.get("realized_gains", 0.0) + unrealized, 2
            )
            self.save()

    # ---------------- EXPORT TO CSV ----------------
    def export_trades_csv(self):
        """Export trade history to CSV string."""
        with self._lock:
            if not self.trades:
                return "type,symbol,quantity,price,total,txn_cost,pnl,date,reason,notes,status\n"
            output = io.StringIO()
            writer = csv.DictWriter(
                output,
                fieldnames=[
                    "type",
                    "symbol",
                    "quantity",
                    "price",
                    "total",
                    "txn_cost",
                    "pnl",
                    "date",
                    "reason",
                    "notes",
                    "status",
                ],
            )
            writer.writeheader()
            for t in self.trades:
                writer.writerow({k: t.get(k, "") for k in writer.fieldnames})
            return output.getvalue()

    def export_positions_csv(self):
        """Export open positions to CSV string."""
        with self._lock:
            positions = self.get_open_positions()
            if not positions:
                return "symbol,quantity,entry_price,current_price,stop_loss,trailing_stop,invested_amount,current_value,unrealized_pnl,entry_date,reason,status\n"
            output = io.StringIO()
            writer = csv.DictWriter(
                output,
                fieldnames=[
                    "symbol",
                    "quantity",
                    "entry_price",
                    "current_price",
                    "stop_loss",
                    "trailing_stop",
                    "invested_amount",
                    "current_value",
                    "unrealized_pnl",
                    "entry_date",
                    "reason",
                    "status",
                ],
            )
            writer.writeheader()
            for symbol, pos in positions.items():
                row = {"symbol": symbol}
                row.update(pos)
                writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
            return output.getvalue()

    # ---------------- AUTOMATED ANALYTICS & EFFICIENCY ----------------
    def get_sell_trades(self):
        with self._lock:
            return [t for t in self.trades if t.get("type") == "SELL"]

    def get_buy_trades(self):
        with self._lock:
            return [t for t in self.trades if t.get("type") == "BUY"]

    def get_open_positions_detail(self):
        return self.get_open_positions()

    def get_performance_analytics(self):
        """Auto-calculate complete performance metrics from all completed trades."""
        with self._lock:
            sell_trades = self.get_sell_trades()
            open_pos_count = len(self.portfolio.get("positions", {}))

            if not sell_trades:
                return {
                    "total_trades": 0,
                    "completed_trades": 0,
                    "winning_trades": 0,
                    "losing_trades": 0,
                    "breakeven_trades": 0,
                    "open_positions": open_pos_count,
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
                    "avg_hold_days": 0.0,
                    "monthly_pnl": {},
                    "symbol_performance": {},
                    "recommendation": "No completed trades yet. Run paper trading first.",
                }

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
            profit_factor = (
                gross_profit / gross_loss
                if gross_loss > 0
                else (float("inf") if gross_profit > 0 else 0.0)
            )
            max_win = max((t.get("pnl", 0) for t in winning), default=0.0)
            max_loss = min((t.get("pnl", 0) for t in losing), default=0.0)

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

            monthly_pnl = {}
            for t in sell_trades:
                d = t.get("date", "")
                if d:
                    m = d[:7]
                    monthly_pnl[m] = round(monthly_pnl.get(m, 0.0) + t.get("pnl", 0), 2)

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
            for s_data in sym_perf.values():
                s_data["win_rate"] = (
                    (s_data["wins"] / s_data["trades"] * 100) if s_data["trades"] > 0 else 0.0
                )
                s_data["avg_pnl"] = (
                    s_data["total_pnl"] / s_data["trades"] if s_data["trades"] > 0 else 0.0
                )

            # Balanced Efficiency Score (weights sum strictly to 1.00)
            pf_norm = min((profit_factor if profit_factor != float("inf") else 2.0) / 2.0, 1.0)
            dd_ratio = abs(max_loss) / max(abs(total_pnl), max(gross_profit, 1.0))
            dd_safety = max(0.0, 100.0 - dd_ratio * 100.0)
            streak_safety = max(0.0, 100.0 - max_consec_losses * 15.0)
            score = (
                win_rate * 0.35
                + (pf_norm * 100.0) * 0.25
                + dd_safety * 0.20
                + streak_safety * 0.20
            )
            score = round(min(100.0, max(0.0, score)), 1)

            if score >= 80:
                grade = "A - Excellent"
                recommendation = "System performing well. Strategy signals are disciplined."
            elif score >= 60:
                grade = "B - Good"
                recommendation = "Solid performance. Continue monitoring risk-reward."
            elif score >= 40:
                grade = "C - Average"
                recommendation = "Needs refinement. Continue paper trading."
            elif score >= 20:
                grade = "D - Poor"
                recommendation = "Weak edge. Review entry criteria and stops."
            else:
                grade = "F - Fail"
                recommendation = "Strategy needs revision. Keep paper mode only."

            return {
                "total_trades": total_count,
                "completed_trades": total_count,
                "winning_trades": win_count,
                "losing_trades": loss_count,
                "breakeven_trades": len(breakeven),
                "open_positions": open_pos_count,
                "win_rate": round(win_rate, 2),
                "total_pnl": round(total_pnl, 2),
                "gross_profit": round(gross_profit, 2),
                "gross_loss": round(gross_loss, 2),
                "net_profit": round(total_pnl, 2),
                "avg_win": round(avg_win, 2),
                "avg_loss": round(avg_loss, 2),
                "profit_factor": round(profit_factor, 2)
                if profit_factor != float("inf")
                else float("inf"),
                "max_win": round(max_win, 2),
                "max_loss": round(max_loss, 2),
                "efficiency_score": score,
                "efficiency_grade": grade,
                "consecutive_wins": consec_wins,
                "consecutive_losses": consec_losses,
                "max_consecutive_wins": max_consec_wins,
                "max_consecutive_losses": max_consec_losses,
                "avg_hold_days": 0.0,
                "monthly_pnl": monthly_pnl,
                "symbol_performance": sym_perf,
                "recommendation": recommendation,
            }

    def get_performance_stats(self):
        """Alias returning the unified performance analytics dictionary."""
        return self.get_performance_analytics()

    def get_decision_log(self):
        """Return all trades with full decision context (why each trade was taken)."""
        with self._lock:
            return [
                {
                    "date": t.get("date", ""),
                    "type": t.get("type", ""),
                    "symbol": t.get("symbol", ""),
                    "quantity": t.get("quantity", 0),
                    "price": t.get("price", 0),
                    "pnl": t.get("pnl", 0),
                    "reason": t.get("reason", ""),
                    "signal_context": t.get("signal_context", {}),
                    "exit_context": t.get("exit_context", {}),
                    "notes": t.get("notes", ""),
                }
                for t in self.trades
            ]

    def get_trade_journal(self):
        """Return trades formatted for journaling display."""
        with self._lock:
            return [
                {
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
                }
                for t in self.trades
            ]

    def update_trade_notes_by_symbol_date(self, symbol, date, notes):
        """Update notes for a specific trade by symbol and date prefix."""
        with self._lock:
            for t in self.trades:
                if t.get("symbol") == symbol and str(t.get("date", "")).startswith(date):
                    t["notes"] = notes
                    self.save()
                    return True, "Notes updated"
            return False, "Trade not found"

    def get_auto_scan_summary(self):
        """Summary of what the agent did during auto-scans."""
        with self._lock:
            buys = [t for t in self.trades if t.get("type") == "BUY"]
            sells = [t for t in self.trades if t.get("type") == "SELL"]
            symbols = [t.get("symbol", "") for t in self.trades if t.get("symbol")]
            return {
                "total_auto_buys": len(buys),
                "total_auto_sells": len(sells),
                "symbols_traded": list(set(symbols)),
                "most_traded_symbol": max(symbols, key=symbols.count) if symbols else None,
            }
