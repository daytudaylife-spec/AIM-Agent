"""
Local ACID SQLite Ledger with relational scan -> signal -> trade lineage.
Zero external database server required (uses Python stdlib sqlite3 in WAL mode).
Automatically seeds from existing JSON files on first run and keeps JSON snapshots synced.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import config
from core.app_helpers import DATA_LOCK


def _connect():
    db_path = Path(config.DB_FILE)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db():
    """Initialize SQLite schema if not already created."""
    with DATA_LOCK:
        with _connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS portfolio_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    data_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS scan_runs (
                    scan_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    market_status TEXT,
                    geo_sentiment TEXT,
                    geo_score INTEGER,
                    geo_regime TEXT,
                    summary TEXT,
                    total_scanned INTEGER,
                    buy_count INTEGER
                );
                CREATE TABLE IF NOT EXISTS signals (
                    signal_id TEXT PRIMARY KEY,
                    scan_id TEXT REFERENCES scan_runs(scan_id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    sector TEXT,
                    signal TEXT NOT NULL,
                    score INTEGER,
                    price REAL,
                    rsi REAL,
                    ema20 REAL,
                    ema50 REAL,
                    adx REAL,
                    vwap REAL,
                    stop_loss REAL,
                    target_price REAL,
                    rr_ratio REAL,
                    auto_executed INTEGER,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS trades (
                    trade_idx INTEGER PRIMARY KEY,
                    signal_id TEXT,
                    scan_id TEXT,
                    type TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL NOT NULL,
                    total REAL NOT NULL,
                    txn_cost REAL NOT NULL,
                    pnl REAL,
                    reason TEXT,
                    notes TEXT,
                    context_json TEXT,
                    status TEXT,
                    date TEXT NOT NULL
                );
                """
            )


def _ensure_initialized():
    init_db()


def ensure_sqlite_ledger():
    """
    Create local SQLite ACID database automatically if missing (e.g. on website visit)
    and seed portfolio_state, trades, and historical scan_runs -> signals lineage
    from existing JSON files if those SQLite tables are empty.
    """
    from core.app_helpers import load_json

    with DATA_LOCK:
        init_db()
        with _connect() as conn:
            has_portfolio = conn.execute("SELECT COUNT(*) FROM portfolio_state").fetchone()[0] > 0
            has_trades = conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] > 0
            has_scans = conn.execute("SELECT COUNT(*) FROM scan_runs").fetchone()[0] > 0

        if not has_portfolio and Path(config.PORTFOLIO_FILE).exists():
            p = load_json(config.PORTFOLIO_FILE, None)
            if isinstance(p, dict):
                save_portfolio_db(p)

        if not has_trades and Path(config.TRADES_FILE).exists():
            t = load_json(config.TRADES_FILE, None)
            if isinstance(t, list) and t:
                replace_trades_db(t)

        if not has_scans and Path(config.SIGNALS_LOG_FILE).exists():
            logs = load_json(config.SIGNALS_LOG_FILE, [])
            if isinstance(logs, list):
                for idx, entry in enumerate(logs[-25:]):
                    if not isinstance(entry, dict):
                        continue
                    scan_id = entry.get("scan_id") or f"HIST_SCAN_{idx}"
                    record_scan_and_signals_db(scan_id, entry)


def save_portfolio_db(portfolio: dict):
    """Persist portfolio state atomically into SQLite."""
    with DATA_LOCK:
        _ensure_initialized()
        now = datetime.now(config.IST).isoformat()
        payload = json.dumps(portfolio, default=str)
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO portfolio_state (id, data_json, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET data_json=excluded.data_json, updated_at=excluded.updated_at
                """,
                (payload, now),
            )


def load_portfolio_db():
    """Load portfolio state from SQLite, or None if not present."""
    with DATA_LOCK:
        _ensure_initialized()
        with _connect() as conn:
            row = conn.execute("SELECT data_json FROM portfolio_state WHERE id = 1").fetchone()
            if row:
                try:
                    return json.loads(row["data_json"])
                except Exception:
                    return None
            return None


def replace_trades_db(trades: list[dict]):
    """Synchronize the ordered trades list atomically in SQLite."""
    with DATA_LOCK:
        _ensure_initialized()
        with _connect() as conn:
            conn.execute("DELETE FROM trades")
            for idx, t in enumerate(trades):
                ctx = {
                    "signal_context": t.get("signal_context", {}),
                    "exit_context": t.get("exit_context", {}),
                }
                conn.execute(
                    """
                    INSERT INTO trades (
                        trade_idx, signal_id, scan_id, type, symbol, quantity, price,
                        total, txn_cost, pnl, reason, notes, context_json, status, date
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        idx,
                        t.get("signal_id", ""),
                        t.get("scan_id", ""),
                        t.get("type", ""),
                        t.get("symbol", ""),
                        float(t.get("quantity", 0) or 0),
                        float(t.get("price", 0) or 0),
                        float(t.get("total", 0) or 0),
                        float(t.get("txn_cost", 0) or 0),
                        t.get("pnl"),
                        t.get("reason", ""),
                        t.get("notes", ""),
                        json.dumps(ctx, default=str),
                        t.get("status", ""),
                        str(t.get("date", "")),
                    ),
                )


def load_trades_db():
    """Load ordered trades list from SQLite, or None if empty/uninitialized."""
    with DATA_LOCK:
        _ensure_initialized()
        with _connect() as conn:
            rows = conn.execute("SELECT * FROM trades ORDER BY trade_idx ASC").fetchall()
            if not rows:
                return None
            out = []
            for r in rows:
                try:
                    ctx = json.loads(r["context_json"] or "{}")
                except Exception:
                    ctx = {}
                item = {
                    "type": r["type"],
                    "symbol": r["symbol"],
                    "quantity": r["quantity"],
                    "price": r["price"],
                    "total": r["total"],
                    "txn_cost": r["txn_cost"],
                    "date": r["date"],
                    "reason": r["reason"],
                    "notes": r["notes"] or "",
                    "status": r["status"],
                    "signal_id": r["signal_id"] or "",
                    "scan_id": r["scan_id"] or "",
                }
                if r["pnl"] is not None:
                    item["pnl"] = r["pnl"]
                if ctx.get("signal_context"):
                    item["signal_context"] = ctx["signal_context"]
                if ctx.get("exit_context"):
                    item["exit_context"] = ctx["exit_context"]
                out.append(item)
            return out


def record_scan_and_signals_db(scan_id: str, log_entry: dict) -> dict[str, str]:
    """
    Persist a ScanRun and its constituent Signals in SQLite with foreign-key lineage.
    Returns mapping of symbol -> signal_id.
    """
    with DATA_LOCK:
        _ensure_initialized()
        results = log_entry.get("results", []) or []
        buy_count = sum(1 for r in results if r.get("signal") == "BUY CANDIDATE")
        ts = str(log_entry.get("timestamp", datetime.now(config.IST).isoformat()))
        signal_map = {}

        with _connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO scan_runs (
                    scan_id, timestamp, market_status, geo_sentiment, geo_score,
                    geo_regime, summary, total_scanned, buy_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    ts,
                    log_entry.get("market_status", ""),
                    log_entry.get("geo_sentiment", "Neutral"),
                    int(log_entry.get("geo_score", 0) or 0),
                    log_entry.get("geo_regime", ""),
                    log_entry.get("geo_summary", ""),
                    len(results),
                    buy_count,
                ),
            )
            for idx, r in enumerate(results):
                sym = r.get("symbol", "")
                if not sym:
                    continue
                sig_id = r.get("signal_id") or f"{scan_id}_{sym}_{idx}"
                r["signal_id"] = sig_id
                r["scan_id"] = scan_id
                signal_map[sym] = sig_id
                conn.execute(
                    """
                    INSERT OR REPLACE INTO signals (
                        signal_id, scan_id, symbol, sector, signal, score, price,
                        rsi, ema20, ema50, adx, vwap, stop_loss, target_price,
                        rr_ratio, auto_executed, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sig_id,
                        scan_id,
                        sym,
                        r.get("sector") or r.get("category", ""),
                        r.get("signal", "WAIT"),
                        int(r.get("score", 0) or 0),
                        r.get("price"),
                        r.get("rsi"),
                        r.get("ema20"),
                        r.get("ema50"),
                        r.get("adx"),
                        r.get("vwap"),
                        r.get("stop_loss"),
                        r.get("target_price"),
                        r.get("risk_reward_ratio"),
                        1 if r.get("auto_executed") else 0,
                        ts,
                    ),
                )
        return signal_map


def get_lineage_stats() -> dict:
    """Return SQLite storage & relational scan -> signal -> trade lineage summary."""
    with DATA_LOCK:
        ensure_sqlite_ledger()
        db_path = Path(config.DB_FILE)
        size_kb = round(db_path.stat().st_size / 1024.0, 1) if db_path.exists() else 0.0
        with _connect() as conn:
            scans = conn.execute("SELECT COUNT(*) FROM scan_runs").fetchone()[0]
            sigs = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
            trds = conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
            joined = conn.execute(
                """
                SELECT t.type, t.symbol, t.price, t.pnl, t.signal_id, t.scan_id,
                       sr.geo_regime, sr.geo_score, s.adx, s.vwap
                FROM trades t
                LEFT JOIN signals s ON t.signal_id = s.signal_id
                LEFT JOIN scan_runs sr ON COALESCE(NULLIF(t.scan_id, ''), s.scan_id) = sr.scan_id
                ORDER BY t.trade_idx DESC
                LIMIT 10
                """
            ).fetchall()
            recent_lineage = [dict(row) for row in joined]
        return {
            "db_path": str(db_path),
            "db_size_kb": size_kb,
            "scan_runs": scans,
            "signals": sigs,
            "trades": trds,
            "recent_lineage": recent_lineage,
        }
