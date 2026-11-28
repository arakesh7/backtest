"""
Workspace initialization command for backtester.
"""

from pathlib import Path
from typing import Dict, List, Optional, Union

STARTER_STRATEGY_TEMPLATE = '''"""
Starter Quantitative Strategy
Created by 'backtester init'.

Pure strategy file: Contains only the strategy logic.
The backtester CLI automatically handles data loading, broker execution,
order routing, and performance tearsheet generation.
"""

from backtester.strategy.base import Strategy


class StarterStrategy(Strategy):
    """
    Example Moving Average Crossover Strategy.
    """

    def __init__(self, broker, fast_period: int = 10, slow_period: int = 30, **kwargs):
        super().__init__(broker, **kwargs)
        self.fast_period = fast_period
        self.slow_period = slow_period

    def on_data(self, ts, data):
        """
        Called on every bar with market data.
        """
        for symbol, bar in data.items():
            bars = self.bar_history[symbol]
            if bars.count < self.slow_period:
                continue

            closes = [b[4] for b in bars.chronological()]
            fast_ma = sum(closes[-self.fast_period:]) / self.fast_period
            slow_ma = sum(closes[-self.slow_period:]) / self.slow_period

            position = self.broker.get_position(symbol)

            # Golden Cross: Enter Long
            if fast_ma > slow_ma and position.size == 0:
                self.buy(symbol, size=10)

            # Death Cross: Exit Position
            elif fast_ma < slow_ma and position.size > 0:
                self.close(symbol)
'''

CONFIG_TEMPLATE = '''# Backtester Workspace Configuration File

[backtest]
initial_capital = 1000000.0
start_date = "2023-01-01"
end_date = "2024-01-01"
frequency = "1d"
symbols = ["RELIANCE", "TCS", "INFY"]

[data]
# Options: "qdata" (binary/feather store) or "csv"
loader = "qdata"
data_dir = "G:/qdata_data"

[execution]
commission_type = "flat"  # "flat", "percentage", or "none"
commission_fee = 20.0
slippage_pct = 0.0005
intra_bar_fill_model = "CONSERVATIVE"

[reporting]
generate_tearsheet = true
output_dir = "reports"
theme = "institutional"  # "institutional" or "simple"
'''


def init_workspace(
    workspace_dir: Optional[Union[str, Path]] = None,
    force: bool = False,
) -> Dict[str, List[str]]:
    """
    Initialize backtester workspace folders and template files.
    """
    root = Path(workspace_dir).resolve() if workspace_dir else Path.cwd().resolve()
    created = []
    skipped = []

    # 1. Directories
    for folder_name in ["strategies", "reports"]:
        folder_path = root / folder_name
        if not folder_path.exists():
            folder_path.mkdir(parents=True, exist_ok=True)
            created.append(f"{folder_name}/")
        else:
            skipped.append(f"{folder_name}/ (exists)")

    # 2. Config file
    config_path = root / "backtest.toml"
    if not config_path.exists() or force:
        config_path.write_text(CONFIG_TEMPLATE.strip() + "\n", encoding="utf-8")
        created.append("backtest.toml")
    else:
        skipped.append("backtest.toml (exists)")

    # 3. Starter strategy file
    starter_path = root / "strategies" / "starter_strategy.py"
    if not starter_path.exists() or force:
        starter_path.write_text(STARTER_STRATEGY_TEMPLATE.strip() + "\n", encoding="utf-8")
        created.append("strategies/starter_strategy.py")
    else:
        skipped.append("strategies/starter_strategy.py (exists)")

    return {"created": created, "skipped": skipped}
