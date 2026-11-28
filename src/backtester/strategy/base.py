import logging
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Optional, Union
import pandas as pd

from ..orders.order import Order
from ..orders.sizer import FixedSizeSizer
from ..data.history import BarHistory

logger = logging.getLogger(__name__)


class Strategy:
    """Base Strategy class to be subclassed for custom strategies.

    Subclasses should implement an `on_bar` or `on_data` method and call
    `self.buy(...)` / `self.sell(...)` to create orders.
    """

    def __init__(self, broker, sizer=None, bar_history=100):
        self.broker = broker
        self.sizer = sizer or FixedSizeSizer(default_size=1)
        self.bar_history = defaultdict(
            lambda: BarHistory(size=bar_history)
        )
        self.wait_for_cool_off_period = False
        self.next_method = None  # 'on_bar' or 'on_data'
        self.market_close_time = (
            datetime.strptime(self.broker.market_close_time, "%H:%M:%S")
            - timedelta(minutes=5)
        ).time()
        self.market_open_time = datetime.strptime(
            self.broker.market_open_time, "%H:%M:%S"
        ).time()

    def next(self, ts, data):
        for symbol in data:
            # Always add the latest bar to the history for each symbol.
            self.bar_history[symbol].add(data[symbol])

        # Always call on_data. The strategy itself is responsible for
        # checking if individual symbols have enough historical data to proceed.
        self.on_data(ts, data)

    def close_on_eod(self, ts: pd.Timestamp):
        """
        Checks if the current timestamp is the market close time and closes all open positions.
        This method should be called by intraday strategies within on_data.
        """
        if self.market_close_time and ts.time() == self.market_close_time:
            logger.info(
                f"Market close time reached at {ts}. Closing all open positions."
            )
            self._close_all_positions()

    def _close_all_positions(self):
        """
        Iterates through all open positions and places market orders to close them.
        """
        for asset in list(self.broker.positions.keys()):
            self.close(asset)

    def close(self, asset: str):
        """
        Closes any open position for the given asset by placing a market order.
        """
        position = self.broker.get_position(asset)
        if position.size > 0:  # Long position
            self.sell(asset, size=position.size)
        elif position.size < 0:  # Short position
            self.buy(asset, size=abs(position.size))

    def on_data(self, ts, data):
        """Override in subclass. Called by the backtesting loop with market data."""
        raise NotImplementedError()

    def buy(
        self,
        asset: str,
        size: int = None,
        order_type: str = "MARKET",
        price: Optional[float] = None,
        trigger_price: Optional[float] = None,
        stop_price: Optional[float] = None,
        entry_price: float = None,
        stop_loss_price: float = None,
        take_profit_price: float = None,
        oco_group_id: Optional[str] = None,
    ) -> Optional[Order]:
        """Place a buy order via the broker. Supported types: MARKET, LIMIT, STOPLIMIT, SL.

        If `size` is None, the configured sizer will be used to determine the order size.
        Returns the created Order instance.
        If `stop_loss_price` or `take_profit_price` is provided, linked protective exit orders
        will automatically be submitted to the broker as an OCO bracket linked to this order.
        """
        if size is None:
            if entry_price is None:
                raise ValueError(
                    "`entry_price` must be provided to the buy method when `size` is not specified for sizer calculation."
                )
            size = self.sizer.get_size(
                self.broker, asset, entry_price, stop_loss_price, side="BUY"
            )

        if not size or size <= 0:
            return None

        order = self.broker.place_order(
            asset=asset,
            size=size,
            side="BUY",
            order_type=order_type,
            price=price,
            trigger_price=trigger_price,
            stop_price=stop_price,
            oco_group_id=oco_group_id,
        )

        # Automatic protective bracket / stop-loss order placement
        if order and (stop_loss_price is not None or take_profit_price is not None):
            bracket_oco = oco_group_id or f"bracket_{order.id}"
            if stop_loss_price is not None:
                self.broker.place_order(
                    asset=asset,
                    size=size,
                    side="SELL",
                    order_type="SL",
                    stop_price=stop_loss_price,
                    parent_id=order.id,
                    oco_group_id=bracket_oco,
                )
            if take_profit_price is not None:
                self.broker.place_order(
                    asset=asset,
                    size=size,
                    side="SELL",
                    order_type="LIMIT",
                    price=take_profit_price,
                    parent_id=order.id,
                    oco_group_id=bracket_oco,
                )

        return order

    def sell(
        self,
        asset: str,
        size: int = None,
        order_type: str = "MARKET",
        price: Optional[float] = None,
        trigger_price: Optional[float] = None,
        stop_price: Optional[float] = None,
        entry_price: float = None,
        stop_loss_price: float = None,
        take_profit_price: float = None,
        oco_group_id: Optional[str] = None,
    ) -> Optional[Order]:
        """Place a sell order via the broker. Supported types: MARKET, LIMIT, STOPLIMIT, SL.

        If `stop_loss_price` or `take_profit_price` is provided, linked protective exit orders
        will automatically be submitted to the broker as an OCO bracket linked to this order.
        """
        if size is None:
            if entry_price is None:
                raise ValueError(
                    "`entry_price` must be provided to the sell method when `size` is not specified for sizer calculation."
                )
            size = self.sizer.get_size(
                self.broker, asset, entry_price, stop_loss_price, side="SELL"
            )

        if not size or size <= 0:
            return None

        order = self.broker.place_order(
            asset=asset,
            size=size,
            side="SELL",
            order_type=order_type,
            price=price,
            trigger_price=trigger_price,
            stop_price=stop_price,
            oco_group_id=oco_group_id,
        )

        # Automatic protective bracket / stop-loss order placement
        if order and (stop_loss_price is not None or take_profit_price is not None):
            bracket_oco = oco_group_id or f"bracket_{order.id}"
            if stop_loss_price is not None:
                self.broker.place_order(
                    asset=asset,
                    size=size,
                    side="BUY",
                    order_type="SL",
                    stop_price=stop_loss_price,
                    parent_id=order.id,
                    oco_group_id=bracket_oco,
                )
            if take_profit_price is not None:
                self.broker.place_order(
                    asset=asset,
                    size=size,
                    side="BUY",
                    order_type="LIMIT",
                    price=take_profit_price,
                    parent_id=order.id,
                    oco_group_id=bracket_oco,
                )

        return order

    def has_open_position(self, asset=None) -> bool:
        if asset is None:
            return len(self.broker.positions) > 0
        else:
            position = self.broker.get_position(asset)
            return position.size != 0

    def on_end(self):
        """Called at the conclusion of a backtest run. Subclasses can override."""
        pass

    def generate_tearsheet(
        self,
        filepath: str = "reports/tearsheet.html",
        title: Optional[str] = None,
        risk_free_rate: float = 0.0,
        theme: Any = "default",
    ) -> str:
        """
        Generates an interactive HTML tearsheet for this strategy.
        Uses the attached backtester if available, or renders directly from broker state.
        """
        bt = getattr(self, "backtester", None)
        if bt is not None:
            return bt.generate_tearsheet(
                filepath=filepath,
                title=title or f"{self.__class__.__name__} Performance Tearsheet",
                risk_free_rate=risk_free_rate,
                theme=theme,
            )

        from ..analytics.tearsheet import Tearsheet
        ts = Tearsheet(
            equity_data=pd.Series([self.broker.equity]),
            trades=list(self.broker.trades.values()),
            initial_cash=getattr(self.broker, "initial_cash", 100000.0),
            title=title or f"{self.__class__.__name__} Performance Tearsheet",
            strategy_name=self.__class__.__name__,
            symbol=getattr(self, "symbol", "Portfolio"),
            risk_free_rate=risk_free_rate,
            theme=theme,
        )
        return ts.save_html(filepath, theme=theme)


class Intraday(Strategy):
    def is_trades_taken_today(self, ts):
        """Returns True if any trade was executed on the same date as ts."""
        return any(
            t.executed_at.date() == ts.date() for t in self.broker.trades.values()
        )


class IntradayMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.market_close_time = (
            datetime.strptime(self.broker.market_close_time, "%H:%M:%S")
            - timedelta(minutes=5)
        ).time()
        self._current_day = None

    def is_new_day(self, ts):
        return self._current_day != ts.date()

    def on_new_day(self, ts):
        self._current_day = ts.date()
        logger.info(f"New day {self._current_day}. Resetting daily state.")
