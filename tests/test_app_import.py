"""Tests for app.py, pages/*, ui_components, main-nav refactoring, and env precedence."""
import ast
import importlib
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
    """Import all core and page modules in one go (catches import/syntax errors)."""
    modules = [
        "config",
        "core.market_data",
        "core.market_discovery",
        "core.database",
        "core.indicators",
        "core.signal_engine",
        "core.risk_manager",
        "core.paper_trading",
        "core.notifications",
        "core.geopolitics",
        "core.backtest",
        "core.optimizer",
        "core.scheduler",
        "core.app_helpers",
        "core.scan_service",
        "core.ui_components",
        "core.worker",
        "pages.dashboard",
        "pages.wallet",
        "pages.run_analysis",
        "pages.portfolio",
        "pages.trade_history",
        "pages.watchlist",
        "pages.geopolitics",
        "pages.analytics",
        "pages.backtest",
        "pages.telegram_recipients",
        "pages.settings",
        "pages.info",
    ]
    for mod_name in modules:
        mod = importlib.import_module(mod_name)
        if mod_name.startswith("pages."):
            assert callable(getattr(mod, "render", None)), f"{mod_name} missing render()"

    import pandas

    df = pandas.DataFrame({"Signal": ["BUY CANDIDATE", "WAIT"]})
    assert hasattr(df.style, "map"), "Styler.map should exist in pandas 3.x"


def test_app_py_ast_parses():
    """Parse app.py AST to ensure it's valid Python."""
    content = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    ast.parse(content)


def test_app_run_scan_cycle_function_exists():
    """Check the run_scan_cycle function source exists in core/scan_service.py."""
    content = (PROJECT_ROOT / "core" / "scan_service.py").read_text(encoding="utf-8")
    assert "def run_scan_cycle" in content


def test_app_style_map_call():
    """The styled dataframe call must use .map (new API) not .applymap."""
    content = (PROJECT_ROOT / "pages" / "dashboard.py").read_text(encoding="utf-8")
    assert "signal_df.style.map" in content
    assert "signal_df.style.applymap" not in content


def test_sidebar_moved_to_main_nav():
    """Verify sidebar navigation has been moved to the main horizontal nav bar."""
    app_src = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert "st.sidebar" not in app_src
    assert 'key="main_nav"' in app_src
    assert "horizontal=True" in app_src

    for page_file in (PROJECT_ROOT / "pages").glob("*.py"):
        assert "st.sidebar" not in page_file.read_text(encoding="utf-8")


def test_responsive_css_present():
    """Verify responsive CSS targets Streamlit columns and phone/tablet breakpoints."""
    css = (PROJECT_ROOT / "core" / "assets" / "style.css").read_text(encoding="utf-8")
    assert '@media (max-width: 640px)' in css
    assert '@media (max-width: 1024px)' in css
    assert 'data-testid="stHorizontalBlock"' in css
    assert ".metric-grid" in css


def test_settings_env_var_precedence(monkeypatch):
    """app_helpers.load_settings() must honor AIM_* env vars over settings.json."""
    from core.app_helpers import load_settings, save_settings

    save_settings({"daily_contribution": 1500.0, "auto_debit": 750.0})
    monkeypatch.setenv("AIM_DAILY_CONTRIBUTION", "2500")
    s = load_settings()
    assert s["daily_contribution"] == 2500.0
    assert s["auto_debit"] == 750.0


def test_html_components_never_emit_code_blocks():
    """Ensure compact_html strips leading whitespace/blank lines so CommonMark never renders <pre><code>."""
    from core.ui_components import compact_html

    out = compact_html(
        """
        <div class="metric-grid">
          <div class="metric-card">
            <span class="metric-label">Test</span>

            <p class="metric-value">123</p>
          </div>
        </div>
        """
    )
    assert "\n" not in out
    assert "    " not in out


def test_app_renders_all_pages_without_exception(monkeypatch):
    """Smoke-test app.py with Streamlit AppTest across pages to catch UI runtime errors."""
    from unittest.mock import patch
    from streamlit.testing.v1 import AppTest

    with (
        patch("core.geopolitics.fetch_rss_headlines", return_value=[]),
        patch("core.market_data.get_current_price", return_value=150.0),
    ):
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.run()
        assert not at.exception, f"Dashboard raised exception: {at.exception}"

        # Navigate across all 12 pages using the main horizontal radio nav
        for target_page in [
            "Wallet",
            "Run Analysis",
            "Portfolio",
            "Trade History",
            "Watchlist",
            "Geopolitics",
            "Analytics",
            "Backtest",
            "Telegram Recipients",
            "Settings",
            "Info",
        ]:
            at.radio(key="main_nav").set_value(target_page).run()
            assert not at.exception, f"Page {target_page} raised exception: {at.exception}"


def test_requirements_streamlit_present():
    reqs = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "streamlit" in reqs
