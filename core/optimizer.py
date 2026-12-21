import json
import itertools
from datetime import datetime, timedelta
from pathlib import Path

from config import (IST, ADAPTIVE_PARAM_GRID, ADAPTIVE_BEST_PARAMS_FILE,
                    ADAPTIVE_TUNE_LOG_FILE, DATA_DIR)
from core.backtest import run_backtest as _run_backtest
from core.geopolitics import load_json as _load_json, save_json as _save_json


def param_grid():
    """Yield every combo from ADAPTIVE_PARAM_GRID as a dict."""
    keys = list(ADAPTIVE_PARAM_GRID.keys())
    values = list(ADAPTIVE_PARAM_GRID.values())
    for combo in itertools.product(*values):
        yield dict(zip(keys, combo))


def _compute_expectancy(total_return_pct, win_rate_pct, max_drawdown_pct,
                        win_weight, return_weight, dd_weight):
    """Score = win_weight*win_rate + return_weight*total_return + dd_weight*(-max_drawdown)."""
    return round(
        win_weight * win_rate_pct +
        return_weight * total_return_pct +
        dd_weight * (-max_drawdown_pct), 2
    )


def evaluate_params(symbol, params, period="6mo", initial_capital=10000):
    """
    Run a backtest on `symbol` using `params`. (The params are carried in the
    signals_log; apply them when calling analyze_asset in the live scan.)
    Returns dict: {score, win_rate, total_return, max_dd, trades}
    """
    result = _run_backtest(symbol, period=period, initial_capital=initial_capital, params=params)
    if not result:
        return {"score": 0, "win_rate": 0, "total_return": 0, "max_dd": 0, "trades": 0}

    score = _compute_expectancy(
        total_return_pct=result["total_return_percent"],
        win_rate_pct=result["win_rate_percent"],
        max_drawdown_pct=result["max_drawdown_percent"],
        win_weight=1.0,
        return_weight=1.0,
        dd_weight=-0.5,
    )

    return {
        "score": score,
        "win_rate": result["win_rate_percent"],
        "total_return": result["total_return_percent"],
        "max_dd": result["max_drawdown_percent"],
        "trades": result["total_trades"]
    }


def auto_tune(symbols=None):
    """
    Scan symbols, evaluate each param combo via backtest, pick the globally best
    combo by expectancy score, persist to ADAPTIVE_BEST_PARAMS_FILE + tune log.
    Returns the best params dict (or None if insufficient data).
    """
    from config import SEGMENT_SYMBOLS

    if symbols is None:
        symbols = []
        for seg in ["Stocks", "ETF", "Gold", "Penny Stocks"]:
            symbols.extend(SEGMENT_SYMBOLS.get(seg, [])[:5])

    best_overall = {"score": -999, "params": None, "symbol": None}

    for sym in symbols:
        for params in param_grid():
            ev = evaluate_params(sym, params, period="6mo", initial_capital=10000)
            if ev["trades"] < 5:
                continue
            if ev["score"] > best_overall["score"]:
                best_overall = {"score": ev["score"], "params": params, "symbol": sym}

    if best_overall["params"]:
        # Persist best params
        with open(ADAPTIVE_BEST_PARAMS_FILE, 'w', encoding='utf-8') as f:
            json.dump(best_overall["params"], f, indent=2)

        # Append to tune log
        tune_log = _load_json(ADAPTIVE_TUNE_LOG_FILE, {
            "last_tune": None,
            "symbols_tuned": [],
            "records": []
        })
        tune_log["last_tune"] = datetime.now(IST).isoformat()
        if best_overall["symbol"] not in tune_log["symbols_tuned"]:
            tune_log["symbols_tuned"].append(best_overall["symbol"])
        tune_log["records"].append({
            "symbol": best_overall["symbol"],
            "params": best_overall["params"],
            "score": best_overall["score"],
            "tune_date": datetime.now(IST).isoformat()
        })
        if len(tune_log["records"]) > 20:
            tune_log["records"] = tune_log["records"][-20:]
        from core.geopolitics import save_json as _save_json
        _save_json(ADAPTIVE_TUNE_LOG_FILE, tune_log)

        return best_overall["params"]

    return None


def load_best_params():
    """Return the persisted best params dict, or None if not yet tuned."""
    try:
        return _load_json(ADAPTIVE_BEST_PARAMS_FILE, None)
    except Exception:
        return None


def reset_adaptive():
    """Clear persisted best params and tune log (fresh start)."""
    import os
    for path in [ADAPTIVE_BEST_PARAMS_FILE, ADAPTIVE_TUNE_LOG_FILE]:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass


def needs_retrain(days=30):
    """Check if enough time has passed since last auto-tune."""
    tune_log = _load_json(ADAPTIVE_TUNE_LOG_FILE, {})
    last_tune = tune_log.get("last_tune", None)
    if not last_tune:
        return True
    try:
        last_dt = datetime.fromisoformat(last_tune)
    except Exception:
        return True
    return datetime.now(IST) - last_dt > timedelta(days=days)


def _outcomes_file():
    return DATA_DIR / "signal_outcomes.json"


def record_outcome(symbol, side, entry_price, exit_price, exit_reason,
                   pnl, hold_days):
    """Record an outcome for a trade (BUY→SELL or auto-buy→sell)."""
    outcomes = _load_json(_outcomes_file(), [])
    outcomes.append({
        "symbol": symbol,
        "side": side,
        "entry_price": entry_price,
        "exit_price": exit_price,
        "exit_reason": exit_reason,
        "pnl": pnl,
        "hold_days": hold_days,
        "date": datetime.now(IST).isoformat()
    })
    # Keep only last 200 outcomes to bound file size
    if len(outcomes) > 200:
        outcomes = outcomes[-200:]
    _save_json(_outcomes_file(), outcomes)


def load_outcomes():
    """Load all recorded trade outcomes."""
    return _load_json(_outcomes_file(), [])


def outcome_stats(symbol=None):
    """Return win rate, total trades, avg pnl for a symbol or all outcomes."""
    outcomes = load_outcomes()
    if symbol:
        outcomes = [o for o in outcomes if o["symbol"] == symbol]
    if not outcomes:
        return {"total_trades": 0, "wins": 0, "win_rate": 0, "avg_pnl": 0}
    wins = [o for o in outcomes if o["pnl"] > 0]
    losses = [o for o in outcomes if o["pnl"] < 0]
    neutral = [o for o in outcomes if o["pnl"] == 0]
    return {
        "total_trades": len(outcomes),
        "wins": len(wins),
        "losses": len(losses),
        "neutral": len(neutral),
        "win_rate": round((len(wins) / len(outcomes)) * 100, 2),
        "avg_pnl": round(sum(o["pnl"] for o in outcomes) / len(outcomes), 2),
        "avg_hold_days": round(sum(o["hold_days"] for o in outcomes) / len(outcomes), 1)
    }


def add_signal_result(symbol, signal, score, signal_strength, price,
                      stop_loss, risk_reward_ratio, auto_executed=False,
                      auto_msg=None):
    """Persist a signal result into the outcomes + signals_log system."""
    outcomes = load_outcomes()
    outcomes.append({
        "symbol": symbol,
        "signal": signal,
        "score": score,
        "signal_strength": signal_strength,
        "price": price,
        "stop_loss": stop_loss,
        "risk_reward_ratio": risk_reward_ratio,
        "auto_executed": auto_executed,
        "auto_msg": auto_msg,
        "date": datetime.now(IST).isoformat()
    })
    # Keep last 200 entries
    if len(outcomes) > 200:
        outcomes = outcomes[-200:]
    _save_json(_outcomes_file(), outcomes)


def get_best_symbols(min_trades=5):
    """Return symbols with best win rates (minimum *min_trades* recorded outcomes)."""
    outcomes = [o for o in load_outcomes() if o.get("pnl") is not None]
    sym_data = {}
    for o in outcomes:
        s = o["symbol"]
        if s not in sym_data:
            sym_data[s] = {"wins": 0, "total": 0}
        sym_data[s]["total"] += 1
        if o["pnl"] > 0:
            sym_data[s]["wins"] += 1
    for s in sym_data:
        sym_data[s]["win_rate"] = (sym_data[s]["wins"] / sym_data[s]["total"]) * 100
    ranked = sorted(
        [s for s, d in sym_data.items() if d["total"] >= min_trades],
        key=lambda s: sym_data[s]["win_rate"],
        reverse=True
    )
    return ranked
