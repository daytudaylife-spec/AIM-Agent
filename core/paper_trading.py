import json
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

    # ---------------- Positions ----------------
    def get_position(self, symbol):
        return self.portfolio.get("positions", {}).get(symbol)

    def get_open_positions(self):
        return self.portfolio.get("positions", {})

    def can_auto_buy(self, price):
        """Check if enough cash for auto debit (₹300 default)."""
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

    def auto_buy(self, symbol, price, stop_loss, reason="Auto Buy - Geopolitics + Technical"):
        """
        Auto debit ₹300 (configurable) from Cash Wallet and create position.
        Moves amount from Cash -> Invested wallet.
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
            "status": "OPEN"
        }

        self.trades.append({
            "type": "BUY",
            "symbol": symbol,
            "quantity": qty,
            "price": price,
            "total": cost,
            "txn_cost": txn_cost,
            "date": str(datetime.now()),
            "reason": reason,
            "status": "OPEN"
        })
        self.save()
        return True, f"Auto Buy {qty}×{symbol} @ ₹{price} | Debited ₹{cost} from Cash Wallet"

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
        # Gains wallet = unrealized gains on open positions
        self.portfolio["gains"] = round(total_current - total_invested, 2)
        self.save()

    def sell_position(self, symbol, price=None, reason="Manual Exit"):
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
        # Realized gain goes to Gains wallet
        self.portfolio["gains"] = round(self.portfolio.get("gains", 0) + realized_pnl, 2)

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
            "status": "CLOSED"
        })
        self.save()
        return True, f"Sell {symbol} @ ₹{price} | Realized P&L: ₹{realized_pnl}"

    def get_trade_history(self):
        return self.trades

    def get_cash(self):
        return self.portfolio.get("cash", 0)

    def set_auto_trade(self, enabled):
        self.portfolio["auto_trade_enabled"] = bool(enabled)
        self.save()