"""Shared pytest fixtures — isolates all tests from the live workspace data/ directory."""
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch):
    """Redirect DATA_DIR, MARKET_CACHE_DIR, and all JSON file paths to tmp_path."""
    data_dir = tmp_path / "data"
    cache_dir = data_dir / "market_cache"
    data_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    path_map = {
        "DATA_DIR": data_dir,
        "MARKET_CACHE_DIR": cache_dir,
        "WATCHLIST_FILE": data_dir / "watchlist.json",
        "PORTFOLIO_FILE": data_dir / "portfolio.json",
        "TRADES_FILE": data_dir / "trades.json",
        "RECIPIENTS_FILE": data_dir / "recipients.json",
        "SETTINGS_FILE": data_dir / "settings.json",
        "SIGNALS_LOG_FILE": data_dir / "signals_log.json",
        "NOTIFICATIONS_FILE": data_dir / "notifications.json",
        "GEOPOLITICS_FILE": data_dir / "geopolitics.json",
        "BACKTEST_FILE": data_dir / "backtest.json",
        "PREMARKET_PLAN_FILE": data_dir / "premarket_plan.json",
        "ADAPTIVE_BEST_PARAMS_FILE": data_dir / "adaptive_best_params.json",
        "ADAPTIVE_TUNE_LOG_FILE": data_dir / "adaptive_tune_log.json",
        "DB_FILE": data_dir / "aim_agent.db",
    }

    for attr, val in path_map.items():
        monkeypatch.setattr(config, attr, val, raising=False)

    # Patch module-level imported path bindings in every loaded/importable core module
    import importlib

    for mod_name in [
        "core.app_helpers",
        "core.database",
        "core.market_data",
        "core.market_discovery",
        "core.paper_trading",
        "core.notifications",
        "core.geopolitics",
        "core.backtest",
        "core.optimizer",
        "core.scan_service",
        "core.worker",
    ]:
        mod = importlib.import_module(mod_name)
        for attr, val in path_map.items():
            if hasattr(mod, attr):
                monkeypatch.setattr(mod, attr, val)

    from core.scan_service import reset_shared_runtime

    reset_shared_runtime()
    yield data_dir
    reset_shared_runtime()
