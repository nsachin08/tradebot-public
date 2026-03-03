"""
Donchian Breakout Strategy (Turtle Trading Inspired).
Uses Donchian Channel for breakout detection, ATR for dynamic stop-loss
sizing, and EMA for trend filtering.

Indicators Used: DonchianChannel, ATR, EMA

Buy Signal:
- Price breaks above Donchian upper channel (new high)
- EMA trend filter confirms uptrend (price > EMA)
- ATR used for position sizing and stop-loss placement

Sell Signal:
- Price breaks below Donchian lower channel (new low)
- EMA confirms downtrend (price < EMA)

One of the most profitable systematic strategies historically.
Works very well on trending Indian large-cap stocks (NIFTY50).
"""

import datetime

import pandas as pd

from Indicators.ATR import ATR
from Indicators.DonchianChannel import DonchianChannel
from Indicators.EMA import EMA
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class DonchianBreakoutStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        donchian_period: int = 20,
        exit_period: int = 10,
        ema_period: int = 50,
        atr_period: int = 14,
        atr_stop_multiplier: float = 2.0,
    ):
        """
        :param donchian_period: Lookback for entry channel (default 20 — classic Turtle)
        :param exit_period: Lookback for exit channel (default 10 — half of entry)
        :param ema_period: EMA period for trend filter
        :param atr_period: ATR period for stop-loss calculation
        :param atr_stop_multiplier: Stop-loss = ATR * this multiplier
        """
        super().__init__(df)
        self.stocks = stocks
        self.donchian_period = donchian_period
        self.exit_period = exit_period
        self.ema_period = ema_period
        self.atr_period = atr_period
        self.atr_stop_multiplier = atr_stop_multiplier

    def generate_signals(self):
        """
        Generate buy/sell signals based on Donchian Channel breakouts
        with EMA trend filter and ATR-based stops.
        Returns list of (action, index_name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        # Entry channel
        dc_entry = DonchianChannel(df_copy, period=self.donchian_period)
        dc_entry.calculate()

        # Exit channel (shorter period)
        dc_exit = DonchianChannel(df_copy.copy(), period=self.exit_period)
        dc_exit.calculate()

        # Trend filter
        ema = EMA(df_copy, period=self.ema_period)
        ema.calculate()

        # Volatility for stop-loss
        atr = ATR(df_copy, period=self.atr_period)
        atr.calculate()

        in_trade = None  # Track: None, 'LONG', 'SHORT'
        entry_price = 0
        stop_loss = 0

        start_idx = max(self.donchian_period, self.ema_period, self.atr_period) + 1

        for i in range(start_idx, len(self.df)):
            try:
                current = self.df.iloc[i]
                prev = self.df.iloc[i - 1]
                close = float(current["Close"])
                prev_close = float(prev["Close"])

                upper = float(dc_entry.upper.iloc[i - 1])  # Previous bar's channel
                lower = float(dc_entry.lower.iloc[i - 1])
                exit_lower = float(dc_exit.lower.iloc[i - 1])
                exit_upper = float(dc_exit.upper.iloc[i - 1])
                ema_val = float(ema.values.iloc[i])
                atr_val = float(atr.values.iloc[i])

                if pd.isna(upper) or pd.isna(ema_val) or pd.isna(atr_val):
                    continue

                # ---- Entry Signals ----
                if in_trade is None:
                    # Long breakout: close breaks above upper channel + above EMA
                    if close > upper and close > ema_val:
                        in_trade = "LONG"
                        entry_price = close
                        stop_loss = close - (atr_val * self.atr_stop_multiplier)
                        signals.append(
                            ("BUY", current.name, current["Close"])
                        )

                    # Short breakout: close breaks below lower channel + below EMA
                    elif close < lower and close < ema_val:
                        in_trade = "SHORT"
                        entry_price = close
                        stop_loss = close + (atr_val * self.atr_stop_multiplier)
                        signals.append(
                            ("SELL", current.name, current["Close"])
                        )

                # ---- Exit Signals ----
                elif in_trade == "LONG":
                    # Exit long: price drops below exit channel lower OR hits stop
                    if close < exit_lower or close < stop_loss:
                        in_trade = None
                        signals.append(
                            ("SELL", current.name, current["Close"])
                        )
                    else:
                        # Trail stop-loss upward
                        new_stop = close - (atr_val * self.atr_stop_multiplier)
                        stop_loss = max(stop_loss, new_stop)

                elif in_trade == "SHORT":
                    # Exit short: price rises above exit channel upper OR hits stop
                    if close > exit_upper or close > stop_loss:
                        in_trade = None
                        signals.append(
                            ("BUY", current.name, current["Close"])
                        )
                    else:
                        new_stop = close + (atr_val * self.atr_stop_multiplier)
                        stop_loss = min(stop_loss, new_stop)

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Donchian breakout error at index {i}: {e}")
                continue

        return signals


if __name__ == "__main__":
    from data.datafetchers import ConfigurableStockData

    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime.today()
    stocks = ["RELIANCE.NS"]

    stock_data_bot = ConfigurableStockData(
        stocks=stocks, start_date=start_date, end_date=end_date, columns="All"
    )
    result = stock_data_bot.fetch(file_name="test")
    strategy = DonchianBreakoutStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
