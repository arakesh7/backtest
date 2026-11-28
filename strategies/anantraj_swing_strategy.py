import sys
from pathlib import Path

# Add 'src' to python path for direct execution
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import numpy as np
import pandas as pd

from backtester import (
    Strategy,
    Broker,
    FixedRiskPercentSizer,
)


class AnantRajSwingStrategy(Strategy):
    """
    High-Probability Trend-Following Swing Strategy for ANANTRAJ.
    
    Trading Logic:
      1. Macro Uptrend: 20-day EMA > 50-day SMA.
      2. Pullback Trigger: Price pulls back to test the 20-day EMA (Day Low <= 20 EMA)
         and confirms support with a green candle (Close > 20 EMA and Close > Open).
      3. Risk Management & Protective Brackets:
         - Stop Loss: Set to the lowest low of the last 5 days (or 5% below entry).
         - Target: 2.5x Reward-to-Risk ratio.
         - Automatic Native OCO Orders: Submits both the SL and TP orders directly
           to the broker with a shared OCO bracket.
      4. Position Sizing:
         - FixedRiskPercentSizer risking 2% of total mark-to-market equity per trade.
    """

    def __init__(
        self,
        broker,
        symbol: str = "ANANTRAJ",
        sizer=None,
        fast_ema: int = 20,
        slow_sma: int = 50,
        rr_ratio: float = 2.5,
        risk_pct: float = 0.05,
    ):
        super().__init__(broker, sizer=sizer, bar_history=120)
        self.symbol = symbol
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
