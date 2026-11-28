"""
Command line interface entry point for backtester.
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from backtester.cli.config import load_config, merge_cli_args
from backtester.cli.init_cmd import init_workspace
from backtester.cli.runner import run_backtest_cli


def parse_param(param_str: str):
    """Parse 'key=value' into (key, typed_value)."""
    if "=" not in param_str:
        raise ValueError(f"Invalid parameter format: '{param_str}'. Expected 'key=value'.")
    key, val = param_str.split("=", 1)
    key = key.strip()
    val = val.strip()

    # Try casting to int, float, bool
    if val.lower() == "true":
        return key, True
    if val.lower() == "false":
        return key, False
    try:
        return key, int(val)
    except ValueError:
        pass
    try:
        return key, float(val)
    except ValueError:
        pass
    return key, val


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backtester",
        description="Institutional Quantitative Backtesting Framework CLI",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Command: init
    init_parser = subparsers.add_parser("init", help="Initialize workspace with folders and starter template")
    init_parser.add_argument(
        "--dir",
        type=str,
        default=".",
        help="Workspace directory to initialize (default: current directory)",
    )
    init_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing configuration and starter strategy",
    )

    # Command: run
    run_parser = subparsers.add_parser("run", help="Run backtest on a strategy file")
    run_parser.add_argument(
        "strategy",
        type=str,
        help="Path to strategy file (e.g. strategies/momentum.py or strategies/momentum.py:MyStrategy)",
    )
    run_parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to backtest.toml configuration file",
    )
    run_parser.add_argument(
        "--start",
        type=str,
        default=None,
        help="Start date in YYYY-MM-DD format",
    )
    run_parser.add_argument(
        "--end",
        type=str,
        default=None,
        help="End date in YYYY-MM-DD format",
    )
    run_parser.add_argument(
        "--capital",
        type=float,
        default=None,
        help="Initial portfolio cash capital in INR",
    )
    run_parser.add_argument(
        "--symbol",
        action="append",
        dest="symbols",
        default=None,
        help="Symbol to backtest (can be repeated, e.g. --symbol RELIANCE --symbol TCS)",
    )
    run_parser.add_argument(
        "--frequency",
        type=str,
        default=None,
        help="Bar frequency (e.g. '1d', '1min')",
    )
    run_parser.add_argument(
        "--data-dir",
        type=str,
        default=None,
        help="Data directory path for QDataLoader or CSVDataLoader",
    )
    run_parser.add_argument(
        "--loader",
        type=str,
        choices=["qdata", "csv"],
        default=None,
        help="Data loader type ('qdata' or 'csv')",
    )
    run_parser.add_argument(
        "--no-report",
        action="store_false",
        dest="report",
        default=None,
        help="Disable automatic HTML tearsheet generation",
    )
    run_parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Output directory for generated tearsheet reports",
    )
    run_parser.add_argument(
        "--theme",
        type=str,
        default=None,
        help="Tearsheet HTML theme ('institutional' or 'simple')",
    )
    run_parser.add_argument(
        "-p", "--param",
        action="append",
        dest="params",
        default=None,
        help="Strategy parameter in key=value format (e.g. -p fast_ema=20)",
    )

    return parser


def main(argv: Optional[List[str]] = None):
    parser = build_parser()
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    if not args.command:
        parser.print_help()
        if not Path("backtest.toml").exists():
            print("\nTip: Run 'backtester init' to initialize your workspace with folders and a starter strategy template.")
        sys.exit(1)

    if args.command == "init":
        res = init_workspace(workspace_dir=args.dir, force=args.force)
        print("Initialized backtester workspace:")
        for item in res["created"]:
            print(f"  + created: {item}")
        for item in res["skipped"]:
            print(f"  - skipped: {item}")
        print("\nReady! Edit strategies/starter_strategy.py and run:")
        print("  backtester run strategies/starter_strategy.py")

    elif args.command == "run":
        # Auto-initialize workspace on first run if needed (strategies/, reports/, backtest.toml)
        init_workspace(".", force=False)

        # Load config and merge CLI arguments
        base_cfg = load_config(args.config)
        cli_args = {
            "start": args.start,
            "end": args.end,
            "capital": args.capital,
            "symbols": args.symbols,
            "frequency": args.frequency,
            "data_dir": args.data_dir,
            "loader": args.loader,
            "report": args.report,
            "output_dir": args.output_dir,
            "theme": args.theme,
        }
        config = merge_cli_args(base_cfg, cli_args)

        # Parse strategy params
        strategy_params = {}
        if args.params:
            for p in args.params:
                try:
                    k, v = parse_param(p)
                    strategy_params[k] = v
                except Exception as e:
                    print(f"Error parsing parameter '{p}': {e}", file=sys.stderr)
                    sys.exit(1)

        try:
            run_backtest_cli(
                strategy_spec=args.strategy,
                config=config,
                strategy_params=strategy_params,
            )
        except Exception as e:
            print(f"\n[Backtester CLI Error]: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
