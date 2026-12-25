import itertools
import os
from datetime import datetime, timedelta

from config import (
    ADAPTIVE_BEST_PARAMS_FILE,
    ADAPTIVE_PARAM_GRID,
    ADAPTIVE_TUNE_LOG_FILE,
    DATA_DIR,
    IST,
    SEGMENT_SYMBOLS,
)
from core.app_helpers import load_json, save_json
from core.backtest import run_backtest as _run_backtest
from core.market_data import fetch_daily_history


def param_grid():
    """Yield every combo from ADAPTIVE_PARAM_GRID as a dict."""
    keys = list(ADAPTIVE_PARAM_GRID.keys())
    values = list(ADAPTIVE_PARAM_GRID.values())
    for combo in itertools.product(*values):
        yield dict(zip(keys, combo))


def _compute_expectancy(
    total_return_pct, win_rate_pct, max_drawdown_pct, win_weight, return_weight, dd_weight
):
    """Score = win_weight*win_rate + return_weight*total_return + dd_weight*max_drawdown."""
    return round(
        win_weight * win_rate_pct
        + return_weight * total_return_pct
        + dd_weight * max_drawdown_pct,
        2,
    )


def evaluate_params(symbol, params, period="6mo", initial_capital=10000, df=None):
    """
    Run a backtest on `symbol` using `params` without overwriting backtest.json.
    Returns dict: {score, win_rate, total_return, max_dd, trades}
    """
    result = _run_backtest(
        symbol,
        period=period,
        initial_capital=initial_capital,
        params=params,
        df=df,
        persist=False,
    )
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
        "trades": result["total_trades"],
    }


def auto_tune(symbols=None, max_symbols=5, max_combos=48):
    """
    Scan symbols, evaluate sampled/bounded param combos via cached backtest,
    pick the globally best combo by expectancy score, persist to
    ADAPTIVE_BEST_PARAMS_FILE + tune log.
    Returns the best params dict (or None if insufficient data).
    """
    if symbols is None:
        symbols = []
        for seg in ["Stocks", "ETF", "Gold", "Penny Stocks"]:
            symbols.extend(SEGMENT_SYMBOLS.get(seg, [])[:2])

    # Normalize list of dicts or symbol strings
    sym_names = [s["symbol"] if isinstance(s, dict) else s for s in symbols][:max_symbols]

    # Evenly sample parameter grid so UI auto-tune completes quickly
    all_combos = list(param_grid())
    if len(all_combos) > max_combos:
        step = max(1, len(all_combos) // max_combos)
        combos = all_combos[::step][:max_combos]
    else:
        combos = all_combos

    best_overall = {"score": -999, "params": None, "symbol": None}

    for sym in sym_names:
        df = fetch_daily_history(sym, period="6mo")
        if df is None or df.empty or len(df) < 100:
            continue
        for params in combos:
            ev = evaluate_params(sym, params, period="6mo", initial_capital=10000, df=df)
            if ev["trades"] < 3:
                continue
            if ev["score"] > best_overall["score"]:
                best_overall = {"score": ev["score"], "params": params, "symbol": sym}

    if best_overall["params"]:
        save_json(ADAPTIVE_BEST_PARAMS_FILE, best_overall["params"])

        tune_log = load_json(
            ADAPTIVE_TUNE_LOG_FILE,
            {"last_tune": None, "symbols_tuned": [], "records": []},
        )
        tune_log["last_tune"] = datetime.now(IST).isoformat()
        if best_overall["symbol"] not in tune_log["symbols_tuned"]:
            tune_log["symbols_tuned"].append(best_overall["symbol"])
        tune_log["records"].append({
            "symbol": best_overall["symbol"],
            "params": best_overall["params"],
            "score": best_overall["score"],
            "tune_date": datetime.now(IST).isoformat(),
        })
        if len(tune_log["records"]) > 20:
            tune_log["records"] = tune_log["records"][-20:]
        save_json(ADAPTIVE_TUNE_LOG_FILE, tune_log)

        return best_overall["params"]

    return None


def load_best_params():
    """Return the persisted best params dict, or None if not yet tuned."""
    try:
        return load_json(ADAPTIVE_BEST_PARAMS_FILE, None)
    except Exception:
        return None


def reset_adaptive():
    """Clear persisted best params and tune log (fresh start)."""
    for path in [ADAPTIVE_BEST_PARAMS_FILE, ADAPTIVE_TUNE_LOG_FILE]:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass


def needs_retrain(days=30):
    """Check if enough time has passed since last auto-tune."""
    tune_log = load_json(ADAPTIVE_TUNE_LOG_FILE, {})
    last_tune = tune_log.get("last_tune", None)
    if not last_tune:
        return True
    try:
        last_dt = datetime.fromisoformat(last_tune)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=IST)
    except Exception:
        return True
    return datetime.now(IST) - last_dt > timedelta(days=days)


def _outcomes_file():
    return DATA_DIR / "signal_outcomes.json"


def record_outcome(symbol, side, entry_price, exit_price, exit_reason, pnl, hold_days):
    """Record an outcome for a trade (BUY->SELL or auto-buy->sell)."""
    outcomes = load_json(_outcomes_file(), [])
    outcomes.append({
        "symbol": symbol,
        "side": side,
        "entry_price": entry_price,
        "exit_price": exit_price,
        "exit_reason": exit_reason,
        "pnl": pnl,
        "hold_days": hold_days,
        "date": datetime.now(IST).isoformat(),
    })
    if len(outcomes) > 200:
        outcomes = outcomes[-200:]
    save_json(_outcomes_file(), outcomes)


def load_outcomes():
    """Load all recorded trade outcomes."""
    return load_json(_outcomes_file(), [])


def outcome_stats(symbol=None):
    """Return win rate, total trades, avg pnl for a symbol or all outcomes."""
    outcomes = [o for o in load_outcomes() if o.get("pnl") is not None]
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
        "avg_hold_days": round(sum(o.get("hold_days", 0) for o in outcomes) / len(outcomes), 1),
    }


def add_signal_result(
    symbol,
    signal,
    score,
    signal_strength,
    price,
    stop_loss,
    risk_reward_ratio,
    auto_executed=False,
    auto_msg=None,
):
    """Persist a signal result into the outcomes system."""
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
        "date": datetime.now(IST).isoformat(),
    })
    if len(outcomes) > 200:
        outcomes = outcomes[-200:]
    save_json(_outcomes_file(), outcomes)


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
        reverse=True,
    )
    return ranked
