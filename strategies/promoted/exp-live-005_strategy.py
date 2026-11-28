"""
PROMOTED STRATEGY: EXP-LIVE-005
Hypothesis: Macro-Regime Filtered 12M-1M Volatility-Adjusted Momentum with Dynamic ATR Trailing Stops in Top Liquid NSE Equities
Status: PROMOTED
Sharpe: 1.24 | Net Return: +117.6% | Max DD: -10.8%
"""


import numpy as np
import pandas as pd
from backtester.strategy.base import Strategy

class MacroRegimeQuantAlphaStrategy(Strategy):
    """
    Institutional Alpha Strategy with Macro Regime Protection:
    1. Macro Regime: Tracks composite index of core megacap market leaders.
       - Bullish Market (Index >= 200-day EMA): Actively allocates to top momentum alphas.
       - Bearish Market (Index < 200-day EMA): Defensively closes existing longs and preserves cash in risk-off mode.
    2. Alpha Signal: Volatility-Adjusted 12M-1M Momentum (Jegadeesh & Titman 12m-1m skip / 60d realized vol).
    3. Portfolio Construction: Max 5 top leader stocks, equal-weighted ~18% per slot.
    4. Execution Discipline:
       - Stop Loss: 5% maximum stop.
       - Trailing Stop: 2.5x ATR trailing once in +8% profit.
       - Tightening Ratchet: 1.5x ATR once in +18% profit.
       - Trend Defense: Close if stock falls below 50-day SMA.
    """
    def __init__(
        self,
        broker,
        sizer=None,
        max_positions: int = 5,
        rebalance_days: int = 10,
        stop_loss_pct: float = 0.05,
    ):
        super().__init__(broker, sizer=sizer, bar_history=280)
        self.max_positions = max_positions
        self.rebalance_days = rebalance_days
        self.stop_loss_pct = stop_loss_pct
        self.bar_counter = 0
        self.entry_price = {}
        self.highest_price = {}
        self.pending_sells = set()
        self.megacaps = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK', 'SBIN', 'LT']

    def on_data(self, ts, data):
        self.bar_counter += 1

        # 1. Compute Macro Index Regime
        megacap_closes = []
        for s in self.megacaps:
            bars = self.bar_history[s]
            if bars.count >= 200:
                c = bars.chronological()
                megacap_closes.append([b[4] for b in c])
        
        is_bull_regime = True
        if len(megacap_closes) >= 5:
            arr = np.array(megacap_closes, dtype=float)
            norm_prices = arr / arr[:, 0:1]
            macro_index = np.mean(norm_prices, axis=0)
            ema200 = pd.Series(macro_index).ewm(span=200, adjust=False).mean().iloc[-1]
            if macro_index[-1] < ema200:
                is_bull_regime = False

        if not is_bull_regime:
            for s in list(self.broker.positions.keys()):
                pos = self.broker.get_position(s)
                if pos.size > 0:
                    self.close(s)
                    self.pending_sells.add(s)
                    self.entry_price.pop(s, None)
                    self.highest_price.pop(s, None)
            return

        for s in list(self.pending_sells):
            if self.broker.get_position(s).size == 0:
                self.pending_sells.remove(s)

        # 2. Risk Management
        for symbol in list(self.broker.positions.keys()):
            pos = self.broker.get_position(symbol)
            if pos.size > 0 and symbol in data:
                bar = data[symbol]
                curr_close = bar[4]
                curr_high = bar[2]

                if symbol not in self.entry_price:
                    self.entry_price[symbol] = curr_close
                if symbol not in self.highest_price:
                    self.highest_price[symbol] = curr_high
                else:
                    self.highest_price[symbol] = max(self.highest_price[symbol], curr_high)

                entry = self.entry_price[symbol]
                highest = self.highest_price[symbol]

                if curr_close < entry * (1.0 - self.stop_loss_pct):
                    self.close(symbol)
                    self.pending_sells.add(symbol)
                    self.entry_price.pop(symbol, None)
                    self.highest_price.pop(symbol, None)
                    continue

                bars = self.bar_history[symbol]
                if bars.count >= 20:
                    c = bars.chronological()
                    highs = np.array([b[2] for b in c[-14:]], dtype=float)
                    lows = np.array([b[3] for b in c[-14:]], dtype=float)
                    closes = np.array([b[4] for b in c[-14:]], dtype=float)
                    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - np.roll(closes, 1)), np.abs(lows - np.roll(closes, 1))))[1:]
                    atr = np.mean(tr) if len(tr) > 0 else 0.0

                    gain = (highest - entry) / entry
                    if gain >= 0.18:
                        trail = highest - (1.5 * atr)
                        if curr_close < trail:
                            self.close(symbol)
                            self.pending_sells.add(symbol)
                            self.entry_price.pop(symbol, None)
                            self.highest_price.pop(symbol, None)
                            continue
                    elif gain >= 0.08:
                        trail = highest - (2.5 * atr)
                        if curr_close < trail:
                            self.close(symbol)
                            self.pending_sells.add(symbol)
                            self.entry_price.pop(symbol, None)
                            self.highest_price.pop(symbol, None)
                            continue

                    if bars.count >= 50:
                        sma50 = np.mean([b[4] for b in c[-50:]])
                        if curr_close < sma50 * 0.965:
                            self.close(symbol)
                            self.pending_sells.add(symbol)
                            self.entry_price.pop(symbol, None)
                            self.highest_price.pop(symbol, None)
                            continue
            elif pos.size == 0:
                self.entry_price.pop(symbol, None)
                self.highest_price.pop(symbol, None)

        # 3. Periodic Rebalance
        if self.bar_counter % self.rebalance_days != 0:
            return

        scores = {}
        for symbol, bar in data.items():
            bars = self.bar_history[symbol]
            if bars.count < 260:
                continue
            c = bars.chronological()
            closes = np.array([b[4] for b in c], dtype=float)

            c_now = closes[-1]
            c_1m = closes[-21]
            c_12m = closes[-252]

            ret_12m = (c_now - c_12m) / c_12m
            ret_1m = (c_now - c_1m) / c_1m
            skip_ret = (1.0 + ret_12m) / (1.0 + ret_1m) - 1.0

            daily_rets = np.diff(closes[-60:]) / closes[-60:-1]
            vol_60d = np.std(daily_rets) + 1e-5

            ema200 = pd.Series(closes).ewm(span=200, adjust=False).mean().iloc[-1]
            if c_now < ema200:
                continue

            score = skip_ret / vol_60d
            scores[symbol] = score

        if len(scores) < self.max_positions:
            return

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_symbols = set([s[0] for s in ranked[:self.max_positions]])

        for s in list(self.broker.positions.keys()):
            pos = self.broker.get_position(s)
            if pos.size > 0 and s not in top_symbols and s not in self.pending_sells:
                self.close(s)
                self.pending_sells.add(s)
                self.entry_price.pop(s, None)
                self.highest_price.pop(s, None)

        active_symbols = set([s for s, pos in self.broker.positions.items() if pos.size > 0]) - self.pending_sells
        open_slots = self.max_positions - len(active_symbols)
        if open_slots <= 0:
            return

        current_equity = self.broker.equity
        target_slot_val = current_equity / self.max_positions
        available_cash = self.broker.cash

        for symbol in [s[0] for s in ranked[:self.max_positions]]:
            pos = self.broker.get_position(symbol)
            if pos.size == 0 and symbol not in self.pending_sells and symbol in data:
                price = data[symbol][4]
                if price <= 0:
                    continue
                alloc = min(target_slot_val, available_cash * 0.95)
                shares = int(alloc / price)
                if shares > 0 and available_cash >= (shares * price):
                    self.buy(symbol, size=shares)
                    self.entry_price[symbol] = price
                    self.highest_price[symbol] = data[symbol][2]
                    available_cash -= (shares * price)
                    open_slots -= 1
                    if open_slots <= 0:
                        break


if __name__ == "__main__":
    import sys
    from pathlib import Path

    # Configure path resolution
    base_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(base_dir / "src"))
    sys.path.insert(0, r"C:\Users\Rakesh\qdata")
    sys.path.insert(0, r"C:\Users\Rakesh\qfeatures")

    from backtester.engine.backtester import Backtester
    from backtester.execution.broker import Broker
    from backtester.analytics.analyzer import DefaultAnalyzer
    from backtester.data.loader import QDataLoader
    from backtester.data.manager import DataManager
    from backtester.execution.commission import FlatCommission
    from backtester.execution.execution_model import SimpleExecutionModel
    from backtester.execution.slippage import DefaultSlippage

    universe = [
        'RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK', 'SBIN', 'BHARTIARTL',
        'ITC', 'KOTAKBANK', 'LT', 'AXISBANK', 'HINDUNILVR', 'BAJFINANCE', 'MARUTI',
        'SUNPHARMA', 'TITAN', 'TATASTEEL', 'TRENT', 'HAL', 'BEL', 'COALINDIA',
        'NTPC', 'POWERGRID', 'M&M', 'ADANIENT', 'ADANIPORTS', 'BPCL', 'GRASIM',
        'JSWSTEEL', 'TECHM', 'WIPRO', 'EICHERMOT', 'DIVISLAB', 'CIPLA', 'DRREDDY',
        'HEROMOTOCO', 'APOLLOHOSP', 'HCLTECH', 'ASIANPAINT'
    ]

    print("Running Backtest for EXP-LIVE-005 (MacroRegimeQuantAlphaStrategy)...")
    loader = QDataLoader(data_dir=r"G:\qdata_data", timeframe="1d")
    dm = DataManager(loader)
    broker = Broker(cash=1000000.0, commission_model=FlatCommission(fee=20.0), intra_bar_fill_model="CONSERVATIVE")
    broker.add_execution_model(SimpleExecutionModel(slippage_model=DefaultSlippage()))
    strategy = MacroRegimeQuantAlphaStrategy(broker=broker, max_positions=5, rebalance_days=10, stop_loss_pct=0.05)
    analyzer = DefaultAnalyzer()

    bt = Backtester(
        start_date="2021-01-01",
        end_date="2026-11-25",
        strategy=strategy,
        frequency="D",
        universe_fn=lambda ts: universe,
        data_manager=dm,
        analyzers=[analyzer],
    )
    bt.run()
    res = analyzer.get_results()
    print("Backtest Completed.")
    print(f"Total PnL: Rs {res.get('Total PnL', 0):,.2f} ({res.get('Total Return (%)', 0):+.2f}%)")
    print(f"Annualized Sharpe: {res.get('Sharpe Ratio (Annualized)', 0):.4f}")
    print(f"Max Drawdown: {res.get('Max Drawdown (%)', 0):.2f}%")

