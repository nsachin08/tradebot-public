"""
RSI + MACD Confluence Strategy.
Generates buy/sell signals when both RSI and MACD agree on direction.
This reduces false signals significantly and works well for 
Indian large-cap and mid-cap stocks on daily timeframe.

Buy Signal: RSI leaves oversold (crosses above 30) + MACD bullish crossover
Sell Signal: RSI leaves overbought (crosses below 70) + MACD bearish crossover
"""

import datetime

import pandas as pd

from Indicators.MACD import MACD
from Indicators.RSI import RSI
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class RSIMACDStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        rsi_period: int = 14,
        rsi_oversold: float = 30.0,
        rsi_overbought: float = 70.0,
        macd_fast: int = 12,
        macd_slow: int = 26,
        macd_signal: int = 9,
    ):
        super().__init__(df)
        self.stocks = stocks
        self.rsi_period = rsi_period
        self.rsi_oversold = rsi_oversold
        self.rsi_overbought = rsi_overbought
        self.macd_fast = macd_fast
        self.macd_slow = macd_slow
        self.macd_signal = macd_signal

    def generate_signals(self):
        """
        Generate buy/sell signals based on RSI + MACD confluence.
        Returns list of (action, (ticker, date), price_dict) tuples.
        """
        signals = []

        rsi_indicator = RSI(self.df.copy(), period=self.rsi_period)
        rsi_indicator.calculate()
        rsi_values = rsi_indicator.values

        macd_indicator = MACD(
            self.df.copy(),
            fast_period=self.macd_fast,
            slow_period=self.macd_slow,
            signal_period=self.macd_signal,
        )
        macd_indicator.calculate()
        macd_line = macd_indicator.macd_line
        signal_line = macd_indicator.signal_line

        for i in range(1, len(self.df)):
            try:
                current = self.df.iloc[i]
                prev_rsi = float(rsi_values.iloc[i - 1])
                curr_rsi = float(rsi_values.iloc[i])
                prev_macd = float(macd_line.iloc[i - 1])
                curr_macd = float(macd_line.iloc[i])
                prev_signal = float(signal_line.iloc[i - 1])
                curr_signal = float(signal_line.iloc[i])

                # Buy: RSI crosses above oversold + MACD bullish crossover
                rsi_buy = curr_rsi > self.rsi_oversold and prev_rsi <= self.rsi_oversold
                macd_buy = curr_macd > curr_signal and prev_macd <= prev_signal

                # Also buy when RSI is recovering AND MACD histogram turns positive
                rsi_recovering = 30 < curr_rsi < 50 and curr_rsi > prev_rsi
                macd_positive_momentum = (curr_macd - curr_signal) > 0 and (
                    prev_macd - prev_signal
                ) <= 0

                if rsi_buy and macd_buy:
                    signals.append(
                        ("BUY", current.name, current["Close"])
                    )
                elif rsi_recovering and macd_positive_momentum:
                    signals.append(
                        ("BUY", current.name, current["Close"])
                    )

                # Sell: RSI crosses below overbought + MACD bearish crossover
                rsi_sell = curr_rsi < self.rsi_overbought and prev_rsi >= self.rsi_overbought
                macd_sell = curr_macd < curr_signal and prev_macd >= prev_signal

                if rsi_sell and macd_sell:
                    signals.append(
                        ("SELL", current.name, current["Close"])
                    )

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Error processing signal at index {i}: {e}")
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
    strategy = RSIMACDStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
