"""
Configuration loader and merger for backtester CLI.
"""

from pathlib import Path
from typing import Any, Dict, Optional, Union
import tomllib

DEFAULT_CONFIG: Dict[str, Any] = {
    "backtest": {
        "initial_capital": 1_000_000.0,
        "start_date": "2023-01-01",
        "end_date": "2024-01-01",
        "frequency": "1d",
        "symbols": ["RELIANCE", "TCS", "INFY"],
    },
    "data": {
        "loader": "qdata",
        "data_dir": "G:/qdata_data",
    },
    "execution": {
        "commission_type": "flat",
        "commission_fee": 20.0,
        "slippage_pct": 0.0005,
        "intra_bar_fill_model": "CONSERVATIVE",
    },
    "reporting": {
        "generate_tearsheet": True,
        "output_dir": "reports",
        "theme": "institutional",
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and k in merged and isinstance(merged[k], dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_config(path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Load configuration from a TOML file and merge with DEFAULT_CONFIG."""
    config = dict(DEFAULT_CONFIG)
    target_path = Path(path) if path else Path("backtest.toml")

    if target_path.is_file():
        with open(target_path, "rb") as f:
            user_config = tomllib.load(f)
            config = _deep_merge(config, user_config)

    return config


def merge_cli_args(config: Dict[str, Any], cli_args: Dict[str, Any]) -> Dict[str, Any]:
    """Override configuration with non-None CLI options."""
    merged = _deep_merge(config, {})

    if cli_args.get("capital") is not None:
        merged["backtest"]["initial_capital"] = float(cli_args["capital"])
    if cli_args.get("start") is not None:
        merged["backtest"]["start_date"] = str(cli_args["start"])
    if cli_args.get("end") is not None:
        merged["backtest"]["end_date"] = str(cli_args["end"])
    if cli_args.get("frequency") is not None:
        merged["backtest"]["frequency"] = str(cli_args["frequency"])
    if cli_args.get("symbols"):
        merged["backtest"]["symbols"] = list(cli_args["symbols"])

    if cli_args.get("data_dir") is not None:
        merged["data"]["data_dir"] = str(cli_args["data_dir"])
    if cli_args.get("loader") is not None:
        merged["data"]["loader"] = str(cli_args["loader"])

    if cli_args.get("report") is not None:
        merged["reporting"]["generate_tearsheet"] = bool(cli_args["report"])
    if cli_args.get("output_dir") is not None:
        merged["reporting"]["output_dir"] = str(cli_args["output_dir"])
    if cli_args.get("theme") is not None:
        merged["reporting"]["theme"] = str(cli_args["theme"])

    return merged
