"""
SuperTrend Strategy.
Uses the SuperTrend indicator for clear trend-following buy/sell signals.

Buy Signal: SuperTrend flips from red (downtrend) to green (uptrend)
Sell Signal: SuperTrend flips from green (uptrend) to red (downtrend)

Extremely popular among Indian retail traders.
Works best with NIFTY50, Bank Nifty, and liquid large-cap stocks.
Default parameters: period=10, multiplier=3
"""

import datetime

import pandas as pd

from Indicators.SuperTrend import SuperTrend
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class SuperTrendStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        period: int = 10,
        multiplier: float = 3.0,
    ):
        super().__init__(df)
        self.stocks = stocks
        self.period = period
        self.multiplier = multiplier

    def generate_signals(self):
        """
        Generate buy/sell signals based on SuperTrend direction changes.
        Returns list of (action, (ticker, date), price) tuples.
        """
        signals = []

        st = SuperTrend(self.df.copy(), period=self.period, multiplier=self.multiplier)
        st.calculate()
        direction = st.direction

        for i in range(1, len(self.df)):
            try:
                current = self.df.iloc[i]
                curr_dir = float(direction.iloc[i])
                prev_dir = float(direction.iloc[i - 1])

                # Buy: direction flips from -1 to 1 (downtrend to uptrend)
                if curr_dir == 1 and prev_dir == -1:
                    signals.append(
                        ("BUY", current.name, current["Close"])
                    )

                # Sell: direction flips from 1 to -1 (uptrend to downtrend)
                elif curr_dir == -1 and prev_dir == 1:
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
    strategy = SuperTrendStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
