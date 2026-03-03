"""
VWAP + RSI Intraday Strategy.
Designed for Indian stock intraday trading.

Buy: Price crosses above VWAP + RSI < 40 (not overbought yet, early entry)
Sell: Price crosses below VWAP + RSI > 60

This strategy works well for liquid NIFTY50 stocks and Bank Nifty components.
"""

import datetime

import pandas as pd

from Indicators.RSI import RSI
from Indicators.VWAP import VWAP
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class VWAPRSIStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        rsi_period: int = 14,
        rsi_buy_threshold: float = 40.0,
        rsi_sell_threshold: float = 60.0,
    ):
        super().__init__(df)
        self.stocks = stocks
        self.rsi_period = rsi_period
        self.rsi_buy_threshold = rsi_buy_threshold
        self.rsi_sell_threshold = rsi_sell_threshold

    def generate_signals(self):
        """
        Generate buy/sell signals based on VWAP + RSI.
        Returns list of (action, name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        vwap = VWAP(df_copy)
        vwap.calculate()
        vwap_values = vwap.vwap

        rsi = RSI(df_copy, period=self.rsi_period)
        rsi.calculate()
        rsi_values = rsi.values

        for i in range(1, len(self.df)):
            try:
                current = self.df.iloc[i]
                close = float(current["Close"])
                prev_close = float(self.df.iloc[i - 1]["Close"])
                curr_vwap = float(vwap_values.iloc[i])
                prev_vwap = float(vwap_values.iloc[i - 1])
                curr_rsi = float(rsi_values.iloc[i])

                # Buy: Price crosses above VWAP + RSI not overbought
                if (
                    close > curr_vwap
                    and prev_close <= prev_vwap
                    and curr_rsi < self.rsi_buy_threshold
                ):
                    signals.append(("BUY", current.name, current["Close"]))

                # Sell: Price crosses below VWAP + RSI not oversold
                elif (
                    close < curr_vwap
                    and prev_close >= prev_vwap
                    and curr_rsi > self.rsi_sell_threshold
                ):
                    signals.append(("SELL", current.name, current["Close"]))

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"VWAP+RSI error at index {i}: {e}")
                continue

        return signals
