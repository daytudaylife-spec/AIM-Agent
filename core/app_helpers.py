"""
Shared helpers for AIM-Agent.
Centralizes thread-safe atomic JSON I/O, watchlist/settings loading, and
notification publishing so background threads and UI pages never race.
"""
import copy
import json
import os
import tempfile
import threading
from datetime import datetime
from pathlib import Path

import config
from config import (
    BACKTEST_FILE,
    DEFAULT_WATCHLIST,
    IST,
    NOTIFICATIONS_FILE,
    SETTINGS_FILE,
    SIGNALS_LOG_FILE,
    WATCHLIST_FILE,
)

# Process-wide lock protecting JSON reads/writes across Streamlit UI + AutoScanner threads.
DATA_LOCK = threading.RLock()


def load_json(path, default=None):
    """Load a JSON file safely under lock; return *default* if missing or malformed."""
    path = Path(path)
    with DATA_LOCK:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return copy.deepcopy(default)


def save_json(path, data):
    """Atomically persist *data* to a JSON file using temp-file + os.replace()."""
    path = Path(path)
    with DATA_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, path)
        except Exception:
            try:
                if os.path.exists(tmp_name):
                    os.remove(tmp_name)
            except OSError:
                pass
            raise


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------
def load_watchlist():
    """Return persisted watchlist, falling back to DEFAULT_WATCHLIST when missing/empty."""
    wl = load_json(WATCHLIST_FILE, None)
    if isinstance(wl, list) and len(wl) > 0:
        return wl
    return copy.deepcopy(DEFAULT_WATCHLIST)


def save_watchlist(watchlist):
    save_json(WATCHLIST_FILE, watchlist)


# ---------------------------------------------------------------------------
# Settings (delegates to config.load_settings so AIM_* env vars always win)
# ---------------------------------------------------------------------------
def load_settings():
    """Load settings with precedence: AIM_* env vars > data/settings.json > defaults."""
    return config.load_settings()


def save_settings(settings):
    """Atomically persist settings to SETTINGS_FILE."""
    save_json(SETTINGS_FILE, settings)


def is_backtest_validated(require_positive=None) -> bool:
    """
    Return True when a persisted backtest exists with >= 1 closed trade
    (and positive return / PF >= 1.0 if *require_positive* is enabled).
    """
    if not Path(BACKTEST_FILE).exists():
        return False
    bt = load_json(BACKTEST_FILE, None)
    if not isinstance(bt, dict) or int(bt.get("total_trades", 0) or 0) <= 0:
        return False
    if require_positive is None:
        require_positive = bool(load_settings().get("require_positive_backtest", False))
    if require_positive:
        return (
            float(bt.get("total_return_percent", 0.0) or 0.0) >= 0.0
            or float(bt.get("profit_factor", 0.0) or 0.0) >= 1.0
        )
    return True


# ---------------------------------------------------------------------------
# Signals log
# ---------------------------------------------------------------------------
def load_signals_log(default=None):
    return load_json(SIGNALS_LOG_FILE, default if default is not None else [])


def save_signals_log(logs):
    save_json(SIGNALS_LOG_FILE, logs)


def get_latest_scan_results():
    """Return the most recent scan's results list from disk, or []."""
    logs = load_signals_log([])
    if isinstance(logs, list) and logs:
        last_entry = logs[-1]
        if isinstance(last_entry, dict):
            results = last_entry.get("results", [])
            if isinstance(results, list):
                return results
    return []


# ---------------------------------------------------------------------------
# Notifications log (thread-safe persistent + UI sync)
# ---------------------------------------------------------------------------
def _format_notification_entry(entry):
    """Normalize a notification dict for UI rendering."""
    ts_raw = str(entry.get("timestamp", ""))
    display_time = entry.get("display_time")
    if not display_time:
        if "T" in ts_raw or len(ts_raw) > 10:
            try:
                display_time = datetime.fromisoformat(ts_raw).strftime("%H:%M:%S")
            except Exception:
                display_time = ts_raw[:8]
        else:
            display_time = ts_raw
    return {
        "schema_version": entry.get("schema_version", 1),
        "message": str(entry.get("message", "")),
        "kind": str(entry.get("kind", "info")),
        "timestamp": display_time,
        "iso_timestamp": ts_raw,
    }


def load_notifications(default=None):
    raw = load_json(NOTIFICATIONS_FILE, default if default is not None else [])
    if not isinstance(raw, list):
        return []
    return [_format_notification_entry(item) for item in raw if isinstance(item, dict)]


def save_notifications(logs):
    """Persist notifications to JSON file."""
    save_json(NOTIFICATIONS_FILE, logs)


def record_notification(message, kind="info"):
    """Thread-safe persistent notification writer (safe from background threads)."""
    now = datetime.now(IST)
    entry = {
        "schema_version": 1,
        "message": str(message),
        "kind": str(kind),
        "display_time": now.strftime("%H:%M:%S"),
        "timestamp": now.isoformat(),
    }
    with DATA_LOCK:
        persistent_logs = load_json(NOTIFICATIONS_FILE, [])
        if not isinstance(persistent_logs, list):
            persistent_logs = []
        persistent_logs.append(entry)
        if len(persistent_logs) > 500:
            persistent_logs = persistent_logs[-500:]
        save_notifications(persistent_logs)
    return _format_notification_entry(entry)


def publish_notification(session_state, message, kind="info", persistent: bool = True):
    """Append a notification to persistent storage and (if provided) Streamlit session state."""
    if persistent:
        formatted = record_notification(message, kind=kind)
    else:
        now = datetime.now(IST)
        formatted = {
            "schema_version": 1,
            "message": str(message),
            "kind": str(kind),
            "timestamp": now.strftime("%H:%M:%S"),
            "iso_timestamp": now.isoformat(),
        }

    if session_state is not None:
        try:
            notifications = list(session_state.get("agent_notifications", []))
            notifications.append(formatted)
            if len(notifications) > 50:
                notifications = notifications[-50:]
            session_state["agent_notifications"] = notifications
        except Exception:
            # Never crash if called outside Streamlit ScriptRunContext
            pass
    return formatted
