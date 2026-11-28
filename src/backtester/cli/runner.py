"""
CLI Strategy execution harness and runner.
"""

from datetime import datetime
import importlib.util
import inspect
import os
from pathlib import Path
import sys
from typing import Any, Dict, Optional, Type

import numpy as np
import pandas as pd

from backtester.strategy.base import Strategy
from backtester.engine.backtester import Backtester
from backtester.execution.broker import Broker
from backtester.execution.commission import FlatCommission, PercentageCommission, NoCommission
from backtester.execution.slippage import Slippage, DefaultSlippage
from backtester.execution.execution_model import SimpleExecutionModel
from backtester.data.manager import DataManager
from backtester.data.loader import QDataLoader, CSVDataLoader, BaseDataLoader
from backtester.analytics.analyzer import DefaultAnalyzer
from backtester.analytics.tearsheet import generate_tearsheet


class PercentSlippage(Slippage):
    """Percentage slippage model."""
    def __init__(self, percent: float = 0.0005):
        self.percent = percent

    def calculate_slippage(self, order, price: float) -> float:
        if getattr(order, "side", "BUY") == "BUY":
            return price * (1.0 + self.percent)
        return price * (1.0 - self.percent)


def load_strategy_class(strategy_spec: str) -> Type[Strategy]:
    """
    Dynamically loads a Strategy class from a file path or 'path/to/file.py:ClassName'.
    """
    class_name = None
    if ":" in strategy_spec:
        # Check if the right-most colon separates a class name (e.g. C:\path\file.py:MyClass)
        parts = strategy_spec.rsplit(":", 1)
        if len(parts) == 2 and parts[1].isidentifier():
            file_part, class_name = parts[0], parts[1]
            file_path = Path(file_part).resolve()
        else:
            file_path = Path(strategy_spec).resolve()
    else:
        file_path = Path(strategy_spec).resolve()

    if not file_path.is_file():
        raise FileNotFoundError(f"Strategy file not found: {file_path}")

    # Add directory to sys.path so intra-directory imports work
    file_dir = str(file_path.parent)
    if file_dir not in sys.path:
        sys.path.insert(0, file_dir)

    module_name = f"_cli_user_strat_{file_path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from spec: {file_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)

    # If explicit class name requested
    if class_name:
        cls = getattr(module, class_name, None)
        if cls is None:
            raise AttributeError(f"Class '{class_name}' not found in '{file_path}'")
        if not (isinstance(cls, type) and issubclass(cls, Strategy)):
            raise TypeError(f"'{class_name}' is not a subclass of Strategy")
        return cls

    # Otherwise auto-discover Strategy subclasses
    candidates = []
    for name, obj in inspect.getmembers(module, inspect.isclass):
        if issubclass(obj, Strategy) and obj is not Strategy and obj.__module__ == module.__name__:
            candidates.append(obj)

    # If none found by module equality (e.g. subclass imported from elsewhere), check any Strategy subclass
    if not candidates:
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, Strategy) and obj is not Strategy:
                candidates.append(obj)

    if not candidates:
        raise ValueError(f"No Strategy subclass found in '{file_path}'")
    if len(candidates) > 1:
        names = [c.__name__ for c in candidates]
        raise ValueError(
            f"Multiple Strategy subclasses found in '{file_path}': {names}. "
            f"Specify class using 'file.py:ClassName'"
        )

    return candidates[0]


def normalize_frequency(freq: str) -> str:
    """Normalize user-friendly frequency strings (e.g. '1d' -> 'D', '1m' -> '1min')."""
    f = str(freq).strip().lower()
    if f in ("d", "1d", "day", "daily"):
        return "D"
    if f in ("1min", "1m", "min", "minute"):
        return "1min"
    return freq


def print_terminal_summary(res: Dict[str, Any], initial_capital: float, title: str):
    """Prints a clean ASCII summary table in the terminal."""
    eq = res.get("Equity Curve", {}).get("equity")
    final_equity = eq.iloc[-1] if eq is not None and len(eq) > 0 else initial_capital
    total_pnl = res.get("Total PnL", final_equity - initial_capital)
    total_ret = res.get("Total Return (%)", ((final_equity - initial_capital) / initial_capital) * 100.0)
    sharpe = res.get("Sharpe Ratio (Annualized)", 0.0)
    max_dd = res.get("Max Drawdown (%)", 0.0)
    win_rate = res.get("Win Rate (%)", 0.0)
    trades = res.get("number of close Trades", 0)

    print("\n" + "=" * 65)
    print(f"  BACKTEST EXECUTION SUMMARY: {title}")
    print("=" * 65)
    print(f"  {'Initial Capital':<26} : Rs {initial_capital:,.2f}")
    print(f"  {'Ending Equity':<26} : Rs {final_equity:,.2f}")
    print(f"  {'Total Net Profit / Loss':<26} : Rs {total_pnl:+,.2f} ({total_ret:+.2f}%)")
    print(f"  {'Annualized Sharpe':<26} : {sharpe:.2f}")
    print(f"  {'Max Drawdown':<26} : {max_dd:.2f}%")
    print(f"  {'Win Rate':<26} : {win_rate:.1f}%")
    print(f"  {'Closed Roundtrips':<26} : {trades}")
    print("=" * 65 + "\n")


def run_backtest_cli(
    strategy_spec: str,
    config: Dict[str, Any],
    strategy_params: Optional[Dict[str, Any]] = None,
    custom_data_loader: Optional[BaseDataLoader] = None,
) -> Dict[str, Any]:
    """
    Executes a backtest using configuration and CLI arguments.
    """
    strategy_cls = load_strategy_class(strategy_spec)

    bt_cfg = config.get("backtest", {})
    data_cfg = config.get("data", {})
    exec_cfg = config.get("execution", {})
    report_cfg = config.get("reporting", {})

    initial_capital = float(bt_cfg.get("initial_capital", 1_000_000.0))
    start_date = str(bt_cfg.get("start_date", "2023-01-01"))
    end_date = str(bt_cfg.get("end_date", "2024-01-01"))
    frequency = normalize_frequency(bt_cfg.get("frequency", "1d"))
    symbols = list(bt_cfg.get("symbols", ["RELIANCE", "TCS", "INFY"]))

    # 1. Broker & Execution Models
    comm_type = exec_cfg.get("commission_type", "flat").lower()
    fee = float(exec_cfg.get("commission_fee", 20.0))
    if comm_type == "percentage":
        commission_model = PercentageCommission(pct=fee)
    elif comm_type == "none":
        commission_model = NoCommission()
    else:
        commission_model = FlatCommission(fee=fee)

    slippage_pct = float(exec_cfg.get("slippage_pct", 0.0005))
    slippage_model = PercentSlippage(percent=slippage_pct) if slippage_pct > 0 else DefaultSlippage()

    broker = Broker(
        cash=initial_capital,
        commission_model=commission_model,
        intra_bar_fill_model=exec_cfg.get("intra_bar_fill_model", "CONSERVATIVE"),
    )
    broker.add_execution_model(SimpleExecutionModel(slippage_model=slippage_model))

    # 2. Data Loader
    if custom_data_loader is not None:
        loader = custom_data_loader
    else:
        loader_type = data_cfg.get("loader", "qdata").lower()
        data_dir = data_cfg.get("data_dir", r"G:\qdata_data")
        if loader_type == "csv":
            loader = CSVDataLoader(data_dir=data_dir)
        else:
            loader = QDataLoader(data_dir=data_dir, timeframe=frequency)

    dm = DataManager(loader)

    # 3. Strategy instantiation
    params = strategy_params or {}
    strategy = strategy_cls(broker=broker, **params)

    # 4. Engine loop
    analyzer = DefaultAnalyzer()
    bt = Backtester(
        start_date=start_date,
        end_date=end_date,
        strategy=strategy,
        frequency=frequency,
        universe_fn=lambda ts: symbols,
        data_manager=dm,
        analyzers=[analyzer],
    )

    print(f"Running backtest for '{strategy_cls.__name__}' from {start_date} to {end_date}...")
    bt.run()

    res = analyzer.get_results()
    print_terminal_summary(res, initial_capital, strategy_cls.__name__)

    # 5. Reporting
    if report_cfg.get("generate_tearsheet", True):
        out_dir = Path(report_cfg.get("output_dir", "reports"))
        out_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = out_dir / f"{strategy_cls.__name__}_{timestamp}.html"

        theme = report_cfg.get("theme", "institutional")
        try:
            generate_tearsheet(
                target=analyzer,
                filepath=report_file,
                title=f"{strategy_cls.__name__} Tearsheet",
                theme=theme,
            )
            print(f"  Interactive HTML tearsheet saved to: {report_file}")
        except Exception as e:
            print(f"  [Warning] Could not generate tearsheet: {e}")

    return res
