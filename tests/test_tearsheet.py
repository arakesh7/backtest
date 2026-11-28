import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from backtester.analytics.metrics import (
    calculate_all_tearsheet_metrics,
    calculate_equity_metrics,
    calculate_drawdown_episodes,
    calculate_trade_metrics,
    calculate_periodic_tables,
    prepare_equity_series,
)
from backtester.analytics.tearsheet import Tearsheet, generate_tearsheet
from backtester.analytics.themes import (
    BaseTheme,
    DefaultTheme,
    InstitutionalTheme,
    SimpleTheme,
    get_theme,
    list_themes,
    register_theme,
)
from backtester.orders.order import Trade


def test_prepare_equity_series():
    # From DataFrame
    dates = pd.date_range("2023-01-01", periods=5, freq="D")
    df = pd.DataFrame({"equity": [100, 105, 102, 108, 110]}, index=dates)
    s = prepare_equity_series(df)
    assert len(s) == 5
    assert s.iloc[-1] == 110.0

    # From List of tuples
    lst = [(dates[i], 100 + i) for i in range(5)]
    s2 = prepare_equity_series(lst)
    assert len(s2) == 5
    assert s2.iloc[-1] == 104.0


def test_calculate_equity_metrics():
    dates = pd.date_range("2023-01-01", "2024-01-01", freq="B")
    # Linear gain from 100,000 to 120,000
    equity = np.linspace(100000.0, 120000.0, len(dates))
    s = pd.Series(equity, index=dates)

    metrics = calculate_equity_metrics(s, initial_cash=100000.0)
    assert metrics["initial_equity"] == 100000.0
    assert metrics["final_equity"] == 120000.0
    assert metrics["total_return_pct"] == 20.0
    assert metrics["total_pnl"] == 20000.0
    assert metrics["cagr_pct"] > 0
    assert metrics["sharpe_ratio"] > 0
    assert metrics["sortino_ratio"] > 0


def test_drawdown_episodes():
    dates = pd.date_range("2023-01-01", periods=10, freq="D")
    # Peak at 100, drop to 80, recover to 100, then drop to 70 and stay
    vals = [100, 100, 90, 80, 95, 100, 90, 70, 75, 70]
    s = pd.Series(vals, index=dates)

    dd = calculate_drawdown_episodes(s)
    assert dd["max_drawdown_pct"] == -30.0  # 100 -> 70
    assert len(dd["top_drawdowns"]) == 2

    # Episode 1 was recovered
    assert dd["top_drawdowns"][1]["status"] == "Recovered"
    assert dd["top_drawdowns"][1]["depth_pct"] == -20.0

    # Episode 2 is unrecovered
    assert dd["top_drawdowns"][0]["status"] == "Unrecovered"
    assert dd["top_drawdowns"][0]["depth_pct"] == -30.0


def test_trade_metrics():
    trades = [
        Trade(asset="A", size=10, price=100.0, side="BUY", commission=20.0, pnl=0.0, executed_at="2023-01-05", order_id="1"),
        Trade(asset="A", size=-10, price=110.0, side="SELL", commission=20.0, pnl=60.0, executed_at="2023-01-10", order_id="2"),
        Trade(asset="A", size=10, price=110.0, side="BUY", commission=20.0, pnl=0.0, executed_at="2023-01-15", order_id="3"),
        Trade(asset="A", size=-10, price=105.0, side="SELL", commission=20.0, pnl=-90.0, executed_at="2023-01-20", order_id="4"),
    ]

    tr = calculate_trade_metrics(trades)
    assert tr["total_fills"] == 4
    assert tr["closed_roundtrips"] == 2
    assert tr["winning_trades"] == 1
    assert tr["losing_trades"] == 1
    assert tr["win_rate_pct"] == 50.0
    assert tr["gross_profit"] == 60.0
    assert tr["gross_loss"] == -90.0
    assert tr["profit_factor"] == round(60.0 / 90.0, 2)
    assert tr["durations"]["avg_days"] == 5.0


def test_periodic_tables():
    dates = pd.date_range("2023-01-01", "2023-12-31", freq="B")
    s = pd.Series(np.linspace(100000, 110000, len(dates)), index=dates)

    per = calculate_periodic_tables(s)
    assert not per["monthly_matrix"].empty
    assert "YTD" in per["monthly_matrix"].columns
    assert per["positive_months_pct"] == 100.0


def test_tearsheet_html_generation():
    dates = pd.date_range("2023-01-01", periods=30, freq="B")
    s = pd.Series(np.linspace(100000, 105000, len(dates)), index=dates)

    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = Path(tmpdir) / "test_tearsheet.html"
        ts = Tearsheet(s, initial_cash=100000.0, title="Unit Test Tearsheet")
        saved_file = ts.save_html(out_path)

        assert Path(saved_file).exists()
        content = Path(saved_file).read_text(encoding="utf-8")
        assert "Unit Test Tearsheet" in content
        assert "<svg" in content
        assert "pathEquityLinear" in content
        assert "tradeLedgerTable" in content


def test_theme_registry():
    themes = list_themes()
    assert "default" in themes
    assert "institutional" in themes
    assert "simple" in themes

    t_default = get_theme("default")
    assert isinstance(t_default, DefaultTheme)

    t_inst = get_theme("institutional")
    assert isinstance(t_inst, InstitutionalTheme)

    t_simple = get_theme("simple")
    assert isinstance(t_simple, SimpleTheme)

    with pytest.raises(ValueError, match="Unknown theme 'nonexistent'"):
        get_theme("nonexistent")


def test_custom_theme_registration():
    class TestCustomTheme(BaseTheme):
        name = "test_custom"
        def render(self, tearsheet):
            return f"<html><body><h1>Custom: {tearsheet.title}</h1></body></html>"

    register_theme("test_custom", TestCustomTheme, override=True)
    assert "test_custom" in list_themes()

    dates = pd.date_range("2023-01-01", periods=10, freq="B")
    s = pd.Series(np.linspace(100, 110, len(dates)), index=dates)

    ts = Tearsheet(s, title="Theme Test", theme="test_custom")
    html = ts.render_html()
    assert "<h1>Custom: Theme Test</h1>" in html


def test_tearsheet_with_simple_theme():
    dates = pd.date_range("2023-01-01", periods=20, freq="B")
    s = pd.Series(np.linspace(100000, 105000, len(dates)), index=dates)

    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = Path(tmpdir) / "test_simple.html"
        ts = Tearsheet(s, initial_cash=100000.0, title="Simple Audit", theme="simple")
        saved_file = ts.save_html(out_path)

        assert Path(saved_file).exists()
        content = Path(saved_file).read_text(encoding="utf-8")
        assert "Simple Audit" in content
        assert "Simple Executive Theme" in content
        assert "Portfolio equity" in content

        # Test overriding theme at render/save time
        inst_html = ts.render_html(theme="institutional")
        assert "pathEquityLinear" in inst_html
        assert "tradeLedgerTable" in inst_html

