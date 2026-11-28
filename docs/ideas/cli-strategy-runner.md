# Backtester CLI & Isolated Strategy Architecture

## Problem Statement
How might we provide a seamless CLI experience (`backtester init` and `backtester run`) that completely decouples quantitative strategy logic from execution harness boilerplate, allowing quant researchers to focus purely on alpha implementation?

---

## 1. Architectural Overview

```
                                    backtester CLI
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
           backtester init                                 backtester run <strategy.py>
                  │                                               │
     ┌────────────┼────────────┐                     ┌────────────┼────────────┐
     ▼            ▼            ▼                     ▼            ▼            ▼
 strategies/   reports/   backtest.toml       Load backtest.toml  Load class  Execute Backtester
     │                         │                     │            │            │
starter_strat.py          Default params       CLI Flag Overrides  Strategy()  Summary & Tearsheet
```

### Pure Strategy Principle
Strategy files contain **only** strategy logic (subclass of `backtester.Strategy`).
Zero runner code, zero broker instantiation, zero data loader code.

### Minimal Scaffolding Layout
`backtester init` generates:
```text
workspace/
├── backtest.toml             # Configuration defaults
├── strategies/
│   └── starter_strategy.py   # Pure strategy template
└── reports/                  # Destination for HTML tearsheets
```

---

## 2. CLI Commands Specification

### `backtester init`
- Checks whether `backtest.toml` or `strategies/` already exists.
- Creates `strategies/` and `reports/` directories.
- Creates a commented `backtest.toml` template with sane defaults.
- Creates `strategies/starter_strategy.py` with a pure `Strategy` class.

### `backtester run <strategy_path>`
Options:
- `<strategy_path>`: Path to Python strategy file (e.g. `strategies/momentum.py` or `strategies/momentum.py:CustomStrategyClass`).
- `--config <path>`: Custom configuration file (default: `backtest.toml`).
- `--start <YYYY-MM-DD>`: Start date override.
- `--end <YYYY-MM-DD>`: End date override.
- `--capital <float>`: Initial capital override.
- `--symbol <name>`: Symbol to include (can be specified multiple times).
- `--data-dir <path>`: Historical data directory override.
- `--frequency <freq>`: Bar frequency (default from config, e.g. `1d`, `1min`).
- `--report / --no-report`: Enable/disable HTML tearsheet generation.
- `--param key=value`: Dynamic strategy parameter overrides.

---

## 3. Workflow & Verification
1. `backtester init` in any directory.
2. Edit `strategies/starter_strategy.py` to write your alpha signals.
3. `backtester run strategies/starter_strategy.py` to test instantly.
