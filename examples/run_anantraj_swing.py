import os
import sys
from pathlib import Path

# Add 'src' to python path for direct execution
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import numpy as np
import pandas as pd

from backtester import (
    Backtester,
    Strategy,
    Broker,
    FixedRiskPercentSizer,
    QDataLoader,
    FlatCommission,
    SimpleExecutionModel,
    DefaultSlippage,
)


class AnantRajSwingStrategy(Strategy):
    """
    High-Probability Trend-Following Swing Strategy for ANANTRAJ.
    
    Logic:
      1. Macro Trend: 20-day EMA > 50-day SMA (Bullish momentum).
      2. Pullback Entry: During the uptrend, price pulls back to test the 20-day EMA
         (Day Low <= 20 EMA) and shows buyer defense (Day Close > 20 EMA and Close > Open).
      3. Risk Management:
         - Stop Loss: Placed at the recent 5-day swing low (or 5% below entry).
         - Profit Target: 2.5x Reward-to-Risk ratio.
         - Automatic Broker OCO Brackets: Submits native SL and Limit TP orders directly
           to the broker so risk is strictly managed on every bar.
      4. Position Sizing:
         - Uses FixedRiskPercentSizer risking 2% of total mark-to-market equity per trade.
    """

    def __init__(
        self,
        broker,
        sizer=None,
        fast_ema: int = 20,
        slow_sma: int = 50,
        rr_ratio: float = 2.5,
        risk_pct: float = 0.05,
    ):
        super().__init__(broker, sizer=sizer, bar_history=120)
        self.symbol = "ANANTRAJ"
        self.fast_ema = fast_ema
        self.slow_sma = slow_sma
        self.rr_ratio = rr_ratio
        self.risk_pct = risk_pct

    def on_data(self, ts, data):
        if self.symbol not in data:
            return

        hist = self.bar_history[self.symbol]
        if hist.count < self.slow_sma + 10:
            return

        # Fetch past-to-present chronological bars
        bars = hist.chronological()
        closes = np.array([b[4] for b in bars], dtype=float)
        lows = np.array([b[3] for b in bars], dtype=float)

        # Technical indicators
        ema20 = pd.Series(closes).ewm(span=self.fast_ema, adjust=False).mean().iloc[-1]
        sma50 = pd.Series(closes).rolling(window=self.slow_sma).mean().iloc[-1]

        bar = data[self.symbol]
        curr_open = float(bar[1])
        curr_high = float(bar[2])
        curr_low = float(bar[3])
        curr_close = float(bar[4])

        pos = self.broker.get_position(self.symbol)

        # Entry condition: No active position, macro uptrend, and bullish pullback to 20 EMA
        if pos.size == 0:
            is_uptrend = ema20 > sma50
            tested_ema = curr_low <= ema20
            bullish_defense = curr_close > ema20 and curr_close > curr_open

            if is_uptrend and tested_ema and bullish_defense:
                recent_swing_low = float(np.min(lows[-5:]))
                stop_price = min(recent_swing_low, curr_close * (1.0 - self.risk_pct))
                risk = curr_close - stop_price

                if risk > 0:
                    target_price = curr_close + (self.rr_ratio * risk)

                    # Submits entry + native OCO stop-loss and take-profit bracket orders
                    self.buy(
                        self.symbol,
                        entry_price=curr_close,
                        stop_loss_price=round(stop_price, 2),
                        take_profit_price=round(target_price, 2),
                    )


def run_anantraj_swing_backtest(
    qdata_data_path: str = r"G:\qdata_data",
    start_date: str = "2023-01-01",
    end_date: str = "2024-12-31",
    initial_cash: float = 100_000.0,
    risk_per_trade_pct: float = 2.0,
):
    print("=" * 70)
    print("  ANANTRAJ SWING TRADING BACKTEST (qdata Parquet Loader)")
    print("=" * 70)
    print(f"Data Directory  : {qdata_data_path}")
    print(f"Ticker          : ANANTRAJ")
    print(f"Backtest Period : {start_date} to {end_date}")
    print(f"Starting Cash   : Rs {initial_cash:,.2f}")
    print(f"Risk Per Trade  : {risk_per_trade_pct}% of MTM Equity")
    print("-" * 70)

    # 1. Initialize qdata high-performance loader (resolves nested catalog automatically)
    loader = QDataLoader(data_dir=qdata_data_path, timeframe="1d")

    # 2. Broker setup with flat exchange commission & conservative fills
    broker = Broker(
        cash=initial_cash,
        commission_model=FlatCommission(fee=20.0),
        intra_bar_fill_model="CONSERVATIVE",
    )
    broker.add_execution_model(SimpleExecutionModel(slippage_model=DefaultSlippage()))

    # 3. Position Sizing: Risk exactly 2% of account equity per trade
    sizer = FixedRiskPercentSizer(risk_percent=risk_per_trade_pct)

    # 4. Strategy initialization
    strategy = AnantRajSwingStrategy(
        broker=broker,
        sizer=sizer,
        fast_ema=20,
        slow_sma=50,
        rr_ratio=2.5,
    )

    # 5. Backtester engine execution
    bt = Backtester(
        start_date=start_date,
        end_date=end_date,
        strategy=strategy,
        frequency="D",
        universe_fn=lambda ts: ["ANANTRAJ"],
        data_loader=loader,
    )

    results = bt.run()
    metrics = results.get("DefaultAnalyzer", {})

    print("\n" + "=" * 70)
    print("  PERFORMANCE METRICS SUMMARY")
    print("=" * 70)

    summary_rows = [
        ("Initial Capital", f"Rs {metrics.get('Initial Equity', initial_cash):,.2f}"),
        ("Final Capital", f"Rs {broker.equity:,.2f}"),
        ("Total Net Profit", f"Rs {metrics.get('Total PnL', 0.0):,.2f}"),
        ("Total Return (%)", f"{metrics.get('Total Return (%)', 0.0):.2f}%"),
        ("Total Fills / Trades", f"{len(broker.trades)} fills ({metrics.get('number of close Trades', 0)} closed roundtrips)"),
        ("Win Rate (%)", f"{metrics.get('Win Rate (%)', 0.0):.2f}%"),
        ("Profit Factor", f"{metrics.get('Profit Factor', 0.0):.2f}"),
        ("Average Win", f"Rs {metrics.get('Average Win', 0.0):,.2f}"),
        ("Average Loss", f"Rs {metrics.get('Average Loss', 0.0):,.2f}"),
        ("Max Drawdown (%)", f"{metrics.get('Max Drawdown (%)', 0.0):.2f}%"),
    ]
    for label, val in summary_rows:
        print(f"  {label:<28} : {val}")

    # Display Trade Log if trades were executed
    if broker.trades:
        print("\n" + "=" * 70)
        print("  EXECUTED TRADE LOG")
        print("=" * 70)
        print(f"  {'Executed At':<22} {'Side':<6} {'Qty':<6} {'Price':<12} {'Fee':<10} {'Net Realized PnL':<18}")
        print("  " + "-" * 74)
        for tid, t in broker.trades.items():
            pnl_str = f"Rs {t.pnl:,.2f}" if t.pnl != 0 else "-- (Entry)"
            print(f"  {str(t.executed_at):<22} {t.side:<6} {abs(t.size):<6} Rs {t.price:<9,.2f} Rs {t.commission:<7,.2f} {pnl_str:<18}")

    # Generate interactive HTML tearsheet
    tearsheet_path = bt.generate_tearsheet(
        filepath="reports/anantraj_swing_tearsheet.html",
        title="ANANTRAJ Swing Trading Strategy Tearsheet",
    )
    print("\n" + "=" * 70)
    print("  INTERACTIVE HTML TEARSHEET GENERATED")
    print("=" * 70)
    print(f"  Saved to: {tearsheet_path}")
    print("=" * 70)

    return results


if __name__ == "__main__":
    run_anantraj_swing_backtest()
