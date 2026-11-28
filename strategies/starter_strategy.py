"""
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
