"""
Institutional Quantitative Tearsheet Generator.

Coordinates backtest performance analytics and delegates presentation rendering
to pluggable, customizable Tearsheet Themes (e.g. 'default', 'institutional', 'simple').
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type, Union
import pandas as pd

from .metrics import calculate_all_tearsheet_metrics
from .themes import (
    BaseTheme,
    DefaultTheme,
    InstitutionalTheme,
    get_theme,
    list_themes,
    register_theme,
)
from .themes.default import (
    _SVG_FONT,
    _build_svg_path,
    generate_drawdown_svg,
    generate_equity_svg,
    generate_monthly_dist_svg,
    generate_rolling_svg,
    generate_trade_pnl_svg,
    generate_trade_scatter_svg,
)


class Tearsheet:
    """
    Renders an institutional, interactive, single-file HTML tear sheet.
    Analytics calculation is decoupled from presentation themes.
    """

    def __init__(
        self,
        equity_data: Any,
        trades: Optional[List[Any]] = None,
        initial_cash: Optional[float] = None,
        risk_free_rate: float = 0.0,
        title: Optional[str] = None,
        strategy_name: Optional[str] = None,
        symbol: Optional[str] = None,
        benchmark_series: Optional[pd.Series] = None,
        theme: Union[str, BaseTheme, Type[BaseTheme], None] = "default",
    ):
        self.title = title or "Quantitative Strategy Backtest Tearsheet"
        self.strategy_name = strategy_name or "AnantRajSwingStrategy"
        self.symbol = symbol or "ANANTRAJ"
        self.trades = trades or []
        self.initial_cash = initial_cash or 100000.0
        self.risk_free_rate = risk_free_rate
        self.benchmark_series = benchmark_series
        self.theme = get_theme(theme)
        self.metrics = calculate_all_tearsheet_metrics(
            equity_data=equity_data,
            trades=self.trades,
            initial_cash=self.initial_cash,
            risk_free_rate=self.risk_free_rate,
            symbol=self.symbol,
        )

    @classmethod
    def from_backtester(
        cls,
        backtester: Any,
        title: Optional[str] = None,
        strategy_name: Optional[str] = None,
        symbol: Optional[str] = None,
        risk_free_rate: float = 0.0,
        benchmark_series: Optional[pd.Series] = None,
        theme: Union[str, BaseTheme, Type[BaseTheme], None] = "default",
    ) -> "Tearsheet":
        equity_curve = None
        for a in backtester.analyzers:
            if hasattr(a, "equity_curve") and a.equity_curve:
                equity_curve = a.equity_curve
                break

        if equity_curve is None:
            equity_curve = pd.Series([backtester._broker.equity])

        trades = list(backtester._broker.trades.values())
        strat_cls = backtester.strategy.__class__.__name__
        strat_title = strategy_name or strat_cls
        sym = symbol or getattr(backtester.strategy, "symbol", "ANANTRAJ")

        init_cash = getattr(backtester._broker, "initial_cash", None)
        if init_cash is None and hasattr(backtester, "strategy") and hasattr(backtester.strategy, "broker"):
            init_cash = getattr(backtester.strategy.broker, "initial_cash", None)
        if init_cash is None:
            for a in backtester.analyzers:
                if hasattr(a, "initial_cash") and a.initial_cash is not None and a.initial_cash > 0:
                    init_cash = a.initial_cash
                    break
        if init_cash is None and equity_curve is not None:
            if isinstance(equity_curve, list) and len(equity_curve) > 0:
                init_cash = float(equity_curve[0][1])
            elif isinstance(equity_curve, pd.Series) and len(equity_curve) > 0:
                init_cash = float(equity_curve.iloc[0])
        if init_cash is None:
            init_cash = 100000.0

        return cls(
            equity_data=equity_curve,
            trades=trades,
            initial_cash=init_cash,
            risk_free_rate=risk_free_rate,
            title=title or f"{sym} Trend-Following Swing Strategy",
            strategy_name=strat_title,
            symbol=sym,
            benchmark_series=benchmark_series,
            theme=theme,
        )

    @classmethod
    def from_analyzer(
        cls,
        analyzer: Any,
        title: Optional[str] = None,
        strategy_name: Optional[str] = None,
        risk_free_rate: float = 0.0,
        theme: Union[str, BaseTheme, Type[BaseTheme], None] = "default",
    ) -> "Tearsheet":
        res = analyzer.get_results()
        eq_df = res.get("Equity Curve", None)
        trades = getattr(analyzer, "trades", [])
        init_cash = res.get("Initial Equity", 100000.0)

        return cls(
            equity_data=eq_df if eq_df is not None else analyzer.equity_curve,
            trades=trades,
            initial_cash=init_cash,
            risk_free_rate=risk_free_rate,
            title=title or "Quantitative Strategy Backtest Tearsheet",
            strategy_name=strategy_name or "Backtested Strategy",
            theme=theme,
        )

    def render_html(
        self,
        theme: Optional[Union[str, BaseTheme, Type[BaseTheme]]] = None,
        **kwargs: Any,
    ) -> str:
        """
        Renders the tearsheet into an HTML string using the active theme.

        Args:
            theme: Optional theme override (name string, BaseTheme instance, or class).
                   If None, uses self.theme.
            **kwargs: Additional theme options passed to the renderer.

        Returns:
            Self-contained HTML document string.
        """
        active_theme = get_theme(theme) if theme is not None else self.theme
        return active_theme.render(self, **kwargs)

    def save_html(
        self,
        filepath: Union[str, Path] = "reports/anantraj_swing_tearsheet.html",
        theme: Optional[Union[str, BaseTheme, Type[BaseTheme]]] = None,
        **kwargs: Any,
    ) -> str:
        """
        Renders and saves the tearsheet HTML to a file on disk.

        Args:
            filepath: Destination file path.
            theme: Optional theme override.
            **kwargs: Additional theme options.

        Returns:
            Absolute file path string of the saved tearsheet.
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        html_content = self.render_html(theme=theme, **kwargs)
        filepath.write_text(html_content, encoding="utf-8")
        return str(filepath.resolve())


def generate_tearsheet(
    target: Any,
    filepath: Union[str, Path] = "reports/anantraj_swing_tearsheet.html",
    title: Optional[str] = None,
    strategy_name: Optional[str] = None,
    risk_free_rate: float = 0.0,
    theme: Union[str, BaseTheme, Type[BaseTheme], None] = "default",
    **kwargs: Any,
) -> str:
    """
    Convenience function to generate and save an HTML tearsheet with theme support.

    Args:
        target: Backtester instance, Analyzer instance, or equity series.
        filepath: Path to output HTML file.
        title: Optional report title.
        strategy_name: Optional strategy name.
        risk_free_rate: Annualized risk-free rate.
        theme: Theme name (e.g. 'default', 'institutional', 'simple'), instance, or class.
        **kwargs: Additional theme options.

    Returns:
        Absolute path to the generated HTML tearsheet.
    """
    if hasattr(target, "strategy") and hasattr(target, "_broker"):
        ts = Tearsheet.from_backtester(
            target,
            title=title,
            strategy_name=strategy_name,
            risk_free_rate=risk_free_rate,
            theme=theme,
        )
    elif hasattr(target, "get_results") and hasattr(target, "equity_curve"):
        ts = Tearsheet.from_analyzer(
            target,
            title=title,
            strategy_name=strategy_name,
            risk_free_rate=risk_free_rate,
            theme=theme,
        )
    else:
        ts = Tearsheet(
            equity_data=target,
            title=title or "Quantitative Strategy Backtest Tearsheet",
            strategy_name=strategy_name,
            risk_free_rate=risk_free_rate,
            theme=theme,
        )

    return ts.save_html(filepath, theme=theme, **kwargs)
