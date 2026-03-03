import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData

from .BaseIndicator import Indicator


class SMA(Indicator):
    """
    Simple Moving Average (SMA) Indicator.
    The SMA is a widely used technical indicator
    that calculates the average price of a security
    over a specified number of periods. It is
    used to smooth out price data and identify trends.
    """

    def __init__(self, data: pd.DataFrame, period: int = 10):
        """
        Initializes the SMA indicator with historical
        price data and a specified period.

        :param data: A pandas DataFrame containing historical
        price data, including 'Close' prices.
        :param period: The number of periods for
        the SMA calculation (default is 10).
        """
        super().__init__(data, period)

    def calculate(self):
        """
        Calculates the Simple Moving Average (SMA) for the given data.
        The SMA is computed as the rolling mean of the 'Close'
        prices over the specified period.
        """
        column_name = f"SMA_{self.period}"
        self.data[column_name] = self.data["Close"].rolling(window=self.period).mean()

        self.values = self.data[column_name]

    def __repr__(self):
        """
        Returns a string representation of the SMA indicator, including the period.
        """
        return f"<{self.__class__.__name__}(period={self.period})>"


if __name__ == "__main__":
    start_date = datetime.datetime(2024, 11, 22)
    end_date = datetime.datetime.today()

    stocks = ["VENUSPIPES.NS"]

    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    result = stock_data_bot.fetch(file_name="VENUSPIPES")

    sma_indicator = SMA(result, period=10)

    sma_indicator.calculate()

    print(sma_indicator.get_values())
