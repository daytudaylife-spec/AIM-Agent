"""Tests for app.py imports and streamlit styling fix (pandas Styler.map)."""
import sys
import subprocess
import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_app_py_compiles():
    """app.py should compile (syntax check)."""
    import py_compile
    py_compile.compile(str(PROJECT_ROOT / "app.py"), doraise=True)


def test_app_py_no_applymap():
    """pandas 3.x removed Styler.applymap; the app must not use it."""
    content = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert "applymap" not in content, "applymap was removed in pandas 3.x"


def test_app_imports_streamlit_and_modules():
    """Import all project modules in one go (catches import errors)."""
    import importlib
    modules = [
        "config",
        "core.market_data",
        "core.indicators",
        "core.signal_engine",
        "core.risk_manager",
        "core.paper_trading",
        "core.notifications",
        "core.geopolitics",
        "core.backtest",
        "core.scheduler",
    ]
    for mod in modules:
        importlib.import_module(mod)
    # streamlit
    import streamlit  # noqa: F401
    # pandas style map exists
    import pandas
    df = pandas.DataFrame({"Signal": ["BUY CANDIDATE", "WAIT"]})
    styler = df.style
    assert hasattr(styler, "map"), "Styler.map should exist in pandas 3.x"


def test_app_py_ast_parses():
    """Parse app.py AST to ensure it's valid Python."""
    content = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    ast.parse(content)


def test_app_run_scan_cycle_function_exists():
    """Check the run_scan_cycle function source exists in app.py."""
    content = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert "def run_scan_cycle" in content


def test_app_style_map_call():
    """The styled dataframe call must use .map (new API) not .applymap."""
    content = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert "signal_df.style.map" in content
    assert "signal_df.style.applymap" not in content


def test_requirements_streamlit_present():
    reqs = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "streamlit" in reqs
