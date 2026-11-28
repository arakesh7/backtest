import os
import sys
import tempfile
from pathlib import Path
import pytest

from backtester.cli.init_cmd import init_workspace
from backtester.cli.config import load_config, merge_cli_args
from backtester.cli.runner import load_strategy_class, run_backtest_cli
from backtester.strategy.base import Strategy


def test_init_workspace_creates_expected_structure():
    with tempfile.TemporaryDirectory() as tmpdir:
        cwd = Path(tmpdir)
        created = init_workspace(cwd)

        assert (cwd / "strategies").is_dir()
        assert (cwd / "reports").is_dir()
        assert (cwd / "backtest.toml").is_file()
        assert (cwd / "strategies" / "starter_strategy.py").is_file()

        # Check starter strategy content is pure strategy
        starter_code = (cwd / "strategies" / "starter_strategy.py").read_text(encoding="utf-8")
        assert "class StarterStrategy(Strategy):" in starter_code
        assert "def on_data(self, ts, data):" in starter_code
        # Ensure no runner boilerplate inside strategy
        assert "Backtester(" not in starter_code
        assert "__main__" not in starter_code


def test_init_workspace_does_not_overwrite_existing():
    with tempfile.TemporaryDirectory() as tmpdir:
        cwd = Path(tmpdir)
        init_workspace(cwd)

        # Modify backtest.toml
        toml_file = cwd / "backtest.toml"
        toml_file.write_text("# custom", encoding="utf-8")

        # Run init again without force
        init_workspace(cwd, force=False)
        assert toml_file.read_text(encoding="utf-8") == "# custom"


def test_config_loader_and_cli_overrides():
    with tempfile.TemporaryDirectory() as tmpdir:
        cwd = Path(tmpdir)
        init_workspace(cwd)

        config = load_config(cwd / "backtest.toml")
        assert config["backtest"]["initial_capital"] > 0
        assert "symbols" in config["backtest"]

        # Override via CLI args
        overrides = {
            "capital": 500000.0,
            "start": "2023-01-01",
            "end": "2023-12-31",
            "symbols": ["RELIANCE", "TCS"],
        }
        merged = merge_cli_args(config, overrides)
        assert merged["backtest"]["initial_capital"] == 500000.0
        assert merged["backtest"]["start_date"] == "2023-01-01"
        assert merged["backtest"]["end_date"] == "2023-12-31"
        assert merged["backtest"]["symbols"] == ["RELIANCE", "TCS"]


def test_load_strategy_class_from_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        strat_file = Path(tmpdir) / "dummy_strategy.py"
        strat_file.write_text(
            "from backtester.strategy.base import Strategy\n\n"
            "class DummyStrat(Strategy):\n"
            "    def on_data(self, ts, data):\n"
            "        pass\n",
            encoding="utf-8",
        )

        cls = load_strategy_class(str(strat_file))
        assert issubclass(cls, Strategy)
        assert cls.__name__ == "DummyStrat"


def test_load_strategy_class_with_explicit_name():
    with tempfile.TemporaryDirectory() as tmpdir:
        strat_file = Path(tmpdir) / "two_strats.py"
        strat_file.write_text(
            "from backtester.strategy.base import Strategy\n\n"
            "class StratA(Strategy):\n"
            "    def on_data(self, ts, data): pass\n\n"
            "class StratB(Strategy):\n"
            "    def on_data(self, ts, data): pass\n",
            encoding="utf-8",
        )

        cls = load_strategy_class(f"{strat_file}:StratB")
        assert cls.__name__ == "StratB"


def test_load_strategy_fails_if_no_strategy():
    with tempfile.TemporaryDirectory() as tmpdir:
        bad_file = Path(tmpdir) / "empty.py"
        bad_file.write_text("x = 10\n", encoding="utf-8")

        with pytest.raises(ValueError, match="No Strategy subclass found"):
            load_strategy_class(str(bad_file))


class MockDataLoader:
    def __init__(self, df):
        self.df = df

    def load(self, symbol: str):
        return self.df.copy()


def test_run_backtest_cli_end_to_end():
    import pandas as pd
    import numpy as np

    # Generate synthetic daily data for backtest
    dates = pd.date_range("2023-01-01", periods=10, freq="B")
    df = pd.DataFrame({
        "open": np.linspace(100, 110, 10),
        "high": np.linspace(101, 111, 10),
        "low": np.linspace(99, 109, 10),
        "close": np.linspace(100, 110, 10),
        "volume": [1000] * 10,
        "ts": dates.strftime("%Y-%m-%d %H:%M:%S"),
    })
    df.index = df["ts"]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        init_workspace(tmp_path)

        # Create pure strategy file
        strat_file = tmp_path / "strategies" / "test_strat.py"
        strat_file.write_text(
            "from backtester.strategy.base import Strategy\n\n"
            "class SimpleBuyStrat(Strategy):\n"
            "    def on_data(self, ts, data):\n"
            "        for symbol in data:\n"
            "            if self.broker.get_position(symbol).size == 0:\n"
            "                self.buy(symbol, size=5)\n",
            encoding="utf-8",
        )

        config = load_config(tmp_path / "backtest.toml")
        config["backtest"]["start_date"] = dates[0].strftime("%Y-%m-%d")
        config["backtest"]["end_date"] = dates[-1].strftime("%Y-%m-%d")
        config["backtest"]["symbols"] = ["TEST_SYM"]
        config["reporting"]["output_dir"] = str(tmp_path / "reports")

        mock_loader = MockDataLoader(df)
        results = run_backtest_cli(
            strategy_spec=str(strat_file),
            config=config,
            custom_data_loader=mock_loader,
        )

        assert "Equity Curve" in results
        # Verify tearsheet HTML generated in reports/
        reports = list((tmp_path / "reports").glob("*.html"))
        assert len(reports) == 1


def test_cli_main_init_command():
    from backtester.cli.main import main, parse_param

    assert parse_param("fast_ema=20") == ("fast_ema", 20)
    assert parse_param("stop_loss=0.05") == ("stop_loss", 0.05)
    assert parse_param("enabled=true") == ("enabled", True)
    assert parse_param("tag=alpha") == ("tag", "alpha")

    with tempfile.TemporaryDirectory() as tmpdir:
        main(["init", "--dir", tmpdir])
        assert (Path(tmpdir) / "backtest.toml").is_file()
        assert (Path(tmpdir) / "strategies" / "starter_strategy.py").is_file()
        assert (Path(tmpdir) / "reports").is_dir()


def test_first_time_run_auto_initializes_workspace():
    from backtester.cli.main import main
    import os

    with tempfile.TemporaryDirectory() as tmpdir:
        orig_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)
            # Create a simple strategy
            strat = Path(tmpdir) / "custom.py"
            strat.write_text(
                "from backtester.strategy.base import Strategy\n\n"
                "class AutoInitStrat(Strategy):\n"
                "    def on_data(self, ts, data): pass\n",
                encoding="utf-8",
            )
            # Invoke main with help or non-existent data to verify workspace is created
            try:
                main(["run", str(strat), "--loader", "csv", "--data-dir", "nonexistent"])
            except Exception:
                pass
            # Workspace folders must be initialized
            assert Path("strategies").is_dir()
            assert Path("reports").is_dir()
            assert Path("backtest.toml").is_file()
        finally:
            os.chdir(orig_cwd)



